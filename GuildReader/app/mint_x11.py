"""X11 capture, focus checks, hotkeys and mouse wheel for the Linux reader."""

import os

import cv2 as cv
import numpy as np
from Xlib import X, XK, display, error
from Xlib.ext import xtest

from reader import ScanError, counter, locate, rows


def require_session():
    session = os.getenv("XDG_SESSION_TYPE", "").lower()
    if session == "wayland" or (session != "x11" and os.getenv("WAYLAND_DISPLAY")):
        raise SystemExit(
            "GuildReader needs X11. Log out and choose an Xorg session at the Mint login screen."
        )
    if not os.getenv("DISPLAY"):
        raise SystemExit(
            "Run GuildReader in a terminal on the same Mint desktop as the game."
        )


def window_id(win):
    return getattr(win, "id", win)


class X11:
    def __init__(self):
        require_session()
        try:
            self.d = display.Display()
        except (error.DisplayError, OSError) as exc:
            raise SystemExit(f"Cannot open X11 display. {exc}") from exc
        if not self.d.has_extension("XTEST"):
            raise SystemExit(
                "This X server lacks the XTEST extension needed to scroll."
            )
        self.root = self.d.screen().root
        self.active_atom = self.d.intern_atom("_NET_ACTIVE_WINDOW")
        self.keycodes = {
            0x77: self.d.keysym_to_keycode(XK.XK_F8),
            0x7B: self.d.keysym_to_keycode(XK.XK_F12),
        }
        if not all(self.keycodes.values()):
            raise SystemExit("The active keyboard layout must include F8 and F12.")
        self.box = self.target = None
        info = self.d.display.info
        depth = self.d.screen().root_depth
        if (
            info.image_byte_order != X.LSBFirst
            or depth not in (24, 32)
            or not any(
                fmt.depth == depth and fmt.bits_per_pixel == 32
                for fmt in info.pixmap_formats
            )
        ):
            raise SystemExit("Use an X11 desktop with standard 24 bit RGB color.")
        self.refresh_size()

    def refresh_size(self):
        size = self.root.get_geometry()
        self.width, self.height = size.width, size.height

    def active(self):
        prop = self.root.get_full_property(self.active_atom, X.AnyPropertyType)
        if prop is not None and len(prop.value):
            return int(prop.value[0])
        return window_id(self.d.get_input_focus().focus)

    def poll(self):
        while self.d.pending_events():
            self.d.next_event()

    def pressed(self, vk):
        code = self.keycodes[vk]
        return bool(self.d.query_keymap()[code // 8] & (1 << (code % 8)))

    def pointer(self):
        pos = self.root.query_pointer()
        return pos.root_x, pos.root_y

    def move(self, point):
        self.root.warp_pointer(*point)
        self.d.sync()

    def under_pointer(self):
        # Window managers can put a frame around a game's client window.
        node = self.root
        for _ in range(32):
            child = node.query_pointer().child
            if not child:
                return False
            if window_id(child) == self.window:
                return True
            node = child
        return False

    def check(self):
        if self.pressed(0x7B):
            raise self.cancel("Stopped with F12.")
        if (
            not self.window
            or self.window in (X.PointerRoot, self.root.id)
            or self.active() != self.window
        ):
            raise ScanError("Focus the game and keep it active throughout the scan.")
        if self.target:
            if max(abs(a - b) for a, b in zip(self.target, self.pointer())) > 5:
                raise ScanError("Mouse moved. Keep it still during the scan.")
            if not self.under_pointer():
                raise ScanError(
                    "The active game must be under the mouse. Try windowed mode."
                )

    def grab(self):
        # After locating the panel, only transfer that region plus a tracking margin.
        if self.box is None:
            self.refresh_size()
            x, y, r, b = 0, 0, self.width, self.height
        else:
            left, top, w, h = self.box
            x, y = max(0, left - 48), max(0, top - 48)
            r, b = min(self.width, left + w + 48), min(self.height, top + h + 48)
        frame = self.root.get_image(x, y, r - x, b - y, X.ZPixmap, 0xFFFFFFFF)
        if frame is None or len(frame.data) != (b - y) * (r - x) * 4:
            raise ScanError("X11 screen capture failed. Try windowed mode.")
        pixels = np.frombuffer(frame.data, dtype=np.uint8).reshape(b - y, r - x, 4)
        gray = cv.cvtColor(pixels, cv.COLOR_BGRA2GRAY)
        if self.box is None:
            return gray
        canvas = np.zeros((self.height, self.width), dtype=np.uint8)
        canvas[y:b, x:r] = gray
        return canvas

    def tick(self, sign):
        button = 4 if sign > 0 else 5
        xtest.fake_input(self.d, X.ButtonPress, button)
        xtest.fake_input(self.d, X.ButtonRelease, button)
        self.d.flush()

    def probe(self):
        gray = self.grab()
        print(f"X11 capture {self.width} x {self.height}. F8, F12 and XTEST available.")
        try:
            _, panel = locate(gray)
            print(
                f"Guild tab found. {counter(panel)[0]} members, {len(rows(panel))} visible."
            )
        except ScanError as exc:
            raise SystemExit(
                f"Keep the Guild tab fully visible beside the terminal. {exc}"
            ) from exc
        print("Probe finished. No scrolling or roster changes.")
