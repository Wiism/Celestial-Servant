import time, cv2
from scroll_reader import read, rows, grade_hint
from automation import ShopScanner
from scroll_market import compare


def changed(frame, patches):
    for (x, y, w, h), old in patches:
        new = frame[y : y + h, x : x + w]
        if old.shape != new.shape or cv2.absdiff(old, new).max() > 45:
            return True
    return False


class ScrollCycle(ShopScanner):
    def __init__(self, market, pool, beep):
        self.market = market
        self.pool = pool
        self.beep = beep
        super().__init__()
        self.job = None
        self.alerts = []
        self.notice = "Ready"
        self.anchor = None

    def control(self, window):
        if self.state == "DEAL":
            if window:
                self.notice = "Close the shop manually, then press F8"
                return
            self.alerts = []
            self.captured_frames[-1] = None
            self.running = True
            self.next_shop()
            self.notice = "Resumed"
            return
        if not self.running and window:
            self.notice = "Close current shop before starting"
            return
        if not self.running and not self.market.available():
            self.notice = "No usable prices. F7 reload"
            return
        self.job = None
        self.anchor = None
        self.notice = "Ready"
        self.toggle()

    def tick(self, frame, shops, window):
        if not self.running:
            return
        if self.state == "WAIT_OPEN" and window:
            self.anchor = window["center"]
            self.until = time.monotonic() + 14
        if self.state in ("READ_SHOP", "WAIT_CLOSE") and window and self.anchor:
            if max(abs(a - b) for a, b in zip(self.anchor, window["center"])) > 8:
                self.stop("BUTTON_MOVED")
                return
        if self.state == "READ_SHOP":
            if time.monotonic() > self.until:
                self.stop("CHECK_SHOP")
                return
            if not window or time.monotonic() < self.deadline:
                return
            if not self.job:
                boxes = rows(frame, self.anchor)
                self.patches = [
                    (b, frame[y : y + h, x : x + w].copy())
                    for b in boxes
                    for x, y, w, h in [b]
                ]
                self.job = self.pool.submit(read, frame.copy(), self.anchor)
                self.notice = "Reading visible rows"
                return
            if not self.job.done():
                return
            result = self.job.result()
            self.job = None
            if rows(frame, self.anchor) != [b for b, _ in self.patches] or changed(
                frame, self.patches
            ):
                self.notice = "Shop changed. Reading again"
                return
            if not self.market.available():
                self.stop("CACHE_EXPIRED")
                return
            self.alerts = []
            items = self.market.items
            for row in result:
                checked = (
                    grade_hint(frame, row)
                    if self.market.settings.get("infer_gold_greater")
                    else row
                )
                deal, reason = compare(
                    checked, items, self.market.settings, time.time()
                )
                if deal and checked != row:
                    deal = deal[0], "Gold icon estimate | " + deal[1], deal[2]
                print(row[1], row[3], "=>", reason, flush=True)
                if deal:
                    self.alerts.append(deal)
            self.notice = f"Read {len(result)} active rows"
            if self.alerts:
                self.captured_frames.append(frame.copy())
                self.stop("DEAL")
                self.notice = "Inspect deal. Close manually then F8"
                self.beep()
                return
        super().update(frame, shops, window)
        # Only retain small placeholders for progress after each ordinary capture.
        if self.captured_frames and self.captured_frames[-1] is not None:
            self.captured_frames[-1] = None
