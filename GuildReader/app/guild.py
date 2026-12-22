"""Windows and Linux guild reader. F8 scans with the wheel. F12 cancels and exits."""

import sys
import time
import ctypes
from ctypes import wintypes
import cv2 as cv
import numpy as np
from reader import ROOT, locate, score, ScanError, rows, signature, counter
from roster import Scan, settings


class Cancelled(ScanError):
    pass


def list_key(panel):
    return tuple(signature(row) for row in rows(panel))


def at_top(panel):
    # The top edge of the blue scrollbar thumb touches the up arrow.
    return float(np.median(panel[234:238, 594:604])) < 183


def aligned(panel):
    """Use the level digits to locate the text baselines between wheel ticks."""
    digits = panel[246:652, 350:416]
    contrast = digits.max(axis=1).astype(int) - digits.min(axis=1)
    active = contrast > 24
    starts = np.flatnonzero(active & ~np.r_[False, active[:-1]]) + 246
    # Digit strokes span 18 pixels. Discard the two cut edges of the viewport.
    ends = np.flatnonzero(active & ~np.r_[active[1:], False]) + 247
    good = starts[
        (ends - starts >= 16) & (ends - starts <= 20) & (starts > 246) & (ends < 652)
    ]
    if not len(good):
        raise ScanError("Waiting for visible levels in the roster")
    bins = np.bincount((good - 258) % 36, minlength=36)
    phase = int(bins.argmax())
    if bins[phase] < len(good) * 0.55:
        raise ScanError("Waiting for the level column to settle")
    if phase == 0:
        return panel
    # Do not read row fragments. The next view can have ten full rows.
    top = 246 + (258 + phase - 246) % 36
    result = panel.copy()
    result[246:652, 24:570] = 255
    for i, y in enumerate(range(top, 631, 36)):
        dest = 258 + 36 * i
        result[dest : dest + 22, 24:570] = panel[y : y + 22, 24:570]
    return result


def overlap(old, new):
    for n in range(min(len(old), len(new)), 0, -1):
        if tuple(old[-n:]) == tuple(new[:n]):
            return n
    return 0


class PanelTracker:
    """Use the player's actual first frame for subsequent location checks."""

    patches = {
        "guild": (20, 108, 300, 152),
        "counter": (400, 116, 518, 144),
        "tab": (318, 50, 452, 88),
        "columns": (16, 204, 574, 240),
        "bottom": (584, 626, 614, 652),
    }

    def __init__(self, gray, box, panel):
        self.box = box
        self.origin = box
        self.references = {
            k: panel[y:b, x:r].copy() for k, (x, y, r, b) in self.patches.items()
        }
        x, y, w, h = box
        # Keep the emblem at native resolution for small position corrections.
        self.dx, self.dy = round(w * 20 / 622), round(h * 108 / 654)
        self.anchor = gray[
            y + self.dy : y + round(h * 152 / 654),
            x + self.dx : x + round(w * 300 / 622),
        ].copy()
        self.reason = ""

    def test(self, gray, box):
        x, y, w, h = box
        if x < 0 or y < 0 or x + w > gray.shape[1] or y + h > gray.shape[0]:
            self.reason = "Guild panel outside the primary display"
            return None
        panel = cv.resize(
            gray[y : y + h, x : x + w], (622, 654), interpolation=cv.INTER_AREA
        )
        scores = {
            k: score(panel[top:b, left:r], self.references[k])
            for k, (left, top, r, b) in self.patches.items()
        }
        hits = {k for k, v in scores.items() if v >= 0.70}
        if (
            len(hits) >= 3
            and hits.intersection(("guild", "counter"))
            and hits.intersection(("columns", "bottom"))
        ):
            return panel
        self.reason = "Panel checks: " + ", ".join(
            f"{k} {v:.2f}" for k, v in scores.items()
        )
        return None

    def track(self, gray):
        panel = self.test(gray, self.box)
        if panel is not None:
            return panel
        x, y, w, h = self.origin
        radius = max(4, round(w * 10 / 622))
        left = max(0, x + self.dx - radius)
        top = max(0, y + self.dy - radius)
        ah, aw = self.anchor.shape
        crop = gray[top : y + self.dy + ah + radius, left : x + self.dx + aw + radius]
        if crop.shape[0] < ah or crop.shape[1] < aw:
            return None
        result = cv.matchTemplate(crop, self.anchor, cv.TM_CCOEFF_NORMED)
        _, best, _, (u, v) = cv.minMaxLoc(result)
        candidate = (left + u - self.dx, top + v - self.dy, w, h)
        if best >= 0.80 and candidate != self.box:
            panel = self.test(gray, candidate)
            if panel is not None:
                self.box = candidate
                return panel
        return None


class Desktop:
    def __init__(self):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QImage

        self.app = QApplication.instance() or QApplication([])
        self.screen = self.app.primaryScreen()
        self.fmt = QImage.Format_Grayscale8
        self.u = ctypes.WinDLL("user32", use_last_error=True)
        self.u.GetForegroundWindow.restype = wintypes.HWND
        self.u.WindowFromPoint.argtypes = [wintypes.POINT]
        self.u.WindowFromPoint.restype = wintypes.HWND
        self.u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.u.GetAncestor.restype = wintypes.HWND
        self.u.mouse_event.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_size_t,
        ]
        self.target = None
        self.box = None

    def pressed(self, vk):
        return bool(self.u.GetAsyncKeyState(vk) & 0x8000)

    def pointer(self):
        p = wintypes.POINT()
        if not self.u.GetCursorPos(ctypes.byref(p)):
            raise ScanError("Cannot read mouse position.")
        return p.x, p.y

    def check(self):
        self.app.processEvents()
        if self.pressed(0x7B):
            raise Cancelled("Stopped with F12.")
        if self.u.GetForegroundWindow() != self.window:
            raise ScanError("Window focus changed.")
        if self.target:
            px, py = self.pointer()
            if max(abs(a - b) for a, b in zip(self.target, (px, py))) > 5:
                raise ScanError("Mouse moved. Keep the mouse still while scanning.")
            hwnd = self.u.WindowFromPoint(wintypes.POINT(px, py))
            if not hwnd or self.u.GetAncestor(hwnd, 2) != self.window:
                raise ScanError("The foreground game must be under the pointer.")

    def grab(self):
        img = self.screen.grabWindow(0).toImage().convertToFormat(self.fmt)
        if img.isNull():
            return None
        # Keep the Qt buffer alive until OpenCV is finished reading it.
        self.frame = img
        return np.frombuffer(img.bits(), dtype=np.uint8).reshape(
            img.height(), img.bytesPerLine()
        )[:, : img.width()]

    def capture(self):
        reason = "Screen capture unavailable"
        for attempt in range(13):
            self.check()
            gray = self.grab()
            if gray is None:
                reason = "Screen capture unavailable"
            elif self.box is None:
                self.box, panel = locate(gray)
                self.tracker = PanelTracker(gray, self.box, panel)
                return panel
            else:
                panel = self.tracker.track(gray)
                if panel is not None:
                    return panel
                reason = self.tracker.reason
            if attempt == 3:
                print("Waiting for the guild panel to redraw...", flush=True)
            self.wait(0.08)
        raise ScanError("Could not confirm the guild panel after 13 frames. " + reason)

    def active(self):
        return self.u.GetForegroundWindow()

    def move(self, point):
        if not self.u.SetCursorPos(*point):
            raise ScanError("Cannot move the pointer to the roster.")

    def tick(self, sign):
        self.u.mouse_event(0x0800, 0, 0, 120 * sign, 0)

    def begin(self):
        self.window = self.active()
        self.box = None
        self.target = None
        panel = self.capture()
        counter(panel)
        self.original = self.pointer()
        x, y, w, h = self.box
        self.target = (x + round(w * 570 / 622), y + round(h * 428 / 654))
        self.check_focus_before_move()
        self.move(self.target)
        self.wait(0.1)
        return self.capture()

    def check_focus_before_move(self):
        if self.active() != self.window:
            raise ScanError("Window focus changed.")

    def poll(self):
        self.app.processEvents()

    def wait(self, seconds):
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            self.check()
            time.sleep(min(0.01, max(0, until - time.monotonic())))

    def wheel(self, delta, delay):
        # Recheck the panel before each group. Send standard wheel events
        # individually because some games discard large combined wheel deltas.
        before = self.capture()
        count = counter(before)
        ticks = abs(delta)
        sign = 1 if delta > 0 else -1
        gap = min(0.012, delay / ticks)
        for i in range(ticks):
            if i:
                self.wait(gap)
            self.check()
            self.tick(sign)
        self.wait(delay - (ticks - 1) * gap)
        reason = "No readable roster"
        for attempt in range(10):
            if attempt:
                self.wait(0.045)
            panel = self.capture()
            try:
                reading = counter(panel)
                view = aligned(panel)
            except ScanError as exc:
                reason = str(exc)
                continue
            if reading != count:
                raise ScanError("Roster count changed during scrolling. Scan again.")
            if (
                attempt < 2
                and cv.norm(before[246:652, 26:204], panel[246:652, 26:204], cv.NORM_L1)
                < 1500
            ):
                continue
            return view
        raise ScanError(reason + ". Try scroll_wait_ms of 300 in settings.json.")

    def settled(self, view):
        # Only wait on a potential new page, never on a tick within a row.
        previous = list_key(view)
        stable = 0
        for _ in range(14):
            self.wait(0.025)
            fresh = self.capture()
            try:
                current = aligned(fresh)
                ids = list_key(current)
            except ScanError:
                stable = 0
                continue
            stable = stable + 1 if previous == ids and ids else 0
            if stable >= 2:
                return current
            previous = ids
        raise ScanError("Could not confirm stable names after scrolling.")

    def restore(self):
        if (
            self.target
            and self.active() == self.window
            and self.pointer() == self.target
        ):
            self.move(self.original)
        self.target = None


def traverse(desktop, scan):
    delay = max(0.05, min(2, float(scan.config.get("scroll_wait_ms", 160)) / 1000))
    limit = max(8, min(200, int(scan.config.get("max_ticks_per_row", 48))))
    rate = max(1, min(4, int(scan.config.get("scroll_rate", 4))))
    panel = desktop.begin()
    expected, _ = counter(panel)
    if expected > 11:
        # The thumb can look like it has reached the top a few ticks early.
        # A wheel tick may move only a fraction of one line.
        unchanged = 0
        for i in range((expected + 2) * limit):
            if at_top(panel):
                break
            previous = list_key(panel)
            panel = desktop.wheel(rate, delay if i == 0 else min(delay, 0.065))
            unchanged = unchanged + rate if list_key(panel) == previous else 0
            if unchanged >= limit:
                break
        panel = desktop.settled(panel)
    scan.add(panel)
    print(f"Read {len(scan.stack)}/{expected}", flush=True)
    ticks = 0
    pace = delay
    # Measure one tick before speeding up. Limit the burst if a single
    # tick scrolls several rows, so adjacent readings still overlap.
    burst = 1
    rows_per_tick = 0
    while not scan.reached_target:
        sent = min(burst, limit - ticks)
        if rows_per_tick >= 1:
            sent = min(sent, max(1, int((expected - len(scan.stack)) / rows_per_tick)))
        view = desktop.wheel(-sent, pace)
        ticks += sent
        ids = list_key(view)
        matched = overlap(scan.keys, ids)
        if not matched or len(ids) > matched:
            view = desktop.settled(view)
            added = scan.add(view)
            if added:
                rows_per_tick = max(rows_per_tick, added / ticks)
                rate = min(rate, max(1, (7 * ticks) // added))
                burst = rate
                print(
                    f"Read {len(scan.stack)}/{expected}",
                    flush=True,
                )
                pace = min(delay, 0.065) if ticks > 1 else delay
                ticks = 0
                continue
        burst = rate
        if ticks == sent and scan.pages == 1:
            print("Scrolling until the next full row is visible...", flush=True)
        if ticks >= limit:
            raise ScanError(
                f"No new full row after {limit} wheel ticks. Check that the list can still scroll."
            )
        pace = min(delay, 0.065)


def notify(success):
    if sys.platform == "win32":
        import winsound

        winsound.MessageBeep(winsound.MB_OK if success else winsound.MB_ICONEXCLAMATION)


def main():
    home = ROOT.parent
    cfg = settings(home)
    if not cfg.get("guild"):
        raise ValueError("Set the guild name in settings.json.")
    if sys.platform.startswith("linux"):
        from mint_x11 import X11

        class LinuxDesktop(X11, Desktop):
            cancel = Cancelled

        desktop = LinuxDesktop()
        if "--probe" in sys.argv:
            desktop.probe()
            return
    elif sys.platform == "win32":
        desktop = Desktop()
    else:
        raise SystemExit("Use Windows or Linux with X11.")
    print("Guild Reader   |   F8 Scan   |   F12 Exit")
    print(
        "Open the Guild tab on the primary display and keep the mouse still during scans."
    )
    while True:
        desktop.poll()
        if desktop.pressed(0x7B):
            return
        if not desktop.pressed(0x77):
            time.sleep(0.025)
            continue
        scan = Scan(cfg)
        try:
            try:
                traverse(desktop, scan)
            finally:
                desktop.restore()
            scan.save(home / "output")
        except (Cancelled, KeyboardInterrupt):
            return
        except Exception as error:
            print(f"Scan not saved. {error} Previous roster unchanged.", flush=True)
            notify(False)
        else:
            notify(True)
        print("Ready. F8 scan, F12 exit.")
        while desktop.pressed(0x77):
            if desktop.pressed(0x7B):
                return
            time.sleep(0.025)


if __name__ == "__main__":
    main()
