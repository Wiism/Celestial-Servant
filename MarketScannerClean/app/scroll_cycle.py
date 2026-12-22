import time
import cv2
from scroll_reader import read, rows, grade_hint, icon_left
from automation import ShopScanner
from scroll_values import value, margins, adjust


class ScrollCycle(ShopScanner):
    def __init__(self, market, pool, beep):
        super().__init__()
        self.market, self.pool, self.beep = market, pool, beep
        self.path = market.base / "settings.json"
        self.limits = margins(self.path)
        self.anchor = None
        self.notice = "Ready"
        self.reset_read()

    def reset_read(self):
        if getattr(self, "job", None):
            self.job.cancel()
        self.job = None
        self.result = None
        self.labels = []
        self.patches = []
        self.show_until = 0
        self.origin = None

    def adjust(self, key):
        adjust(self.path, self.limits, key)

    def control(self, window):
        if self.state == "DEAL":
            if window:
                self.notice = "Close the shop manually, then F8"
                return
            self.reset_read()
            self.running = True
            self.next_shop()
            self.notice = "Resumed"
            return
        if not self.running and window:
            self.notice = "Close shop before starting"
            return
        if not self.running and not self.market.available():
            self.notice = "No current prices. F7 reload"
            return
        self.reset_read()
        self.anchor = None
        self.notice = "Ready"
        self.toggle()

    def inspect(self, frame, center):
        boxes = rows(frame, center)
        if (
            self.origin != center
            or boxes != [b for b, _ in self.patches]
            or any(
                cv2.absdiff(old, frame[y : y + h, icon_left(x,w) : x + w]).max() > 45
                for (x, y, w, h), old in self.patches
            )
        ):
            self.reset_read()
            self.origin = center
            self.patches = [
                ((x, y, w, h), frame[y : y + h, icon_left(x,w) : x + w].copy())
                for x, y, w, h in boxes
            ]
        if self.result is None:
            if self.job is None:
                self.job = self.pool.submit(read, frame.copy(), center)
                return False
            if not self.job.done():
                return False
            self.result = []
            for raw in self.job.result():
                checked = grade_hint(frame, raw, self.market.items)
                self.result.append((checked, checked != raw))
            self.job = None
        now = time.time()
        items = self.market.items
        self.labels = [
            v
            for r, guess in self.result
            if (v := value(r, items, self.market.settings, self.limits, now, guess))
        ]
        return True

    def tick(self, frame, shops, window):
        if not window:
            self.reset_read()
        if not self.running:
            if window:
                self.inspect(frame, window["center"])
            return
        if self.state == "WAIT_OPEN" and window:
            self.anchor = window["center"]
            self.until = time.monotonic() + 15
        if self.state in ("READ_SHOP", "WAIT_CLOSE") and window and self.anchor:
            if max(abs(a - b) for a, b in zip(self.anchor, window["center"])) > 8:
                self.stop("BUTTON_MOVED")
                return
        if self.state == "READ_SHOP":
            now = time.monotonic()
            if now > self.until and not (self.show_until and window):
                self.stop("CHECK_SHOP")
                return
            if not window or now < self.deadline:
                return
            if not self.inspect(frame, self.anchor):
                self.notice = "Reading shop"
                return
            if not self.market.available():
                self.stop("CACHE_EXPIRED")
                return
            if any(v["tone"] == "green" for v in self.labels):
                self.captured_frames.append(None)
                self.stop("DEAL")
                self.notice = "Close shop manually then F8"
                self.beep()
                return
            if self.labels and not self.show_until:
                self.show_until = now + 1.5
                self.until = self.show_until + 15
            self.notice = f"{len(self.labels)} scrolls"
            if now < self.show_until:
                return
        super().update(frame, shops, window)
        if self.captured_frames:
            self.captured_frames[-1] = None
