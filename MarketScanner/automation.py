
import pyautogui
import time

pyautogui.PAUSE = 0.01
pyautogui.FAILSAFE = True

OPEN_TIMEOUT = 2.0
CLOSE_TIMEOUT = 1.0
SETTLE_TIME = 0.15
READ_DELAY = 0.15

MAX_CLOSE_RETRIES = 3
MAX_OPEN_RETRIES = 1

PARK_POSITION = (100, 400)


class ShopScanner:

    def __init__(self):
        self.running = False
        self.state = "IDLE"

        self.queue = []
        self.index = 0
        self.deadline = 0

        self.close_attempts = 0
        self.open_attempts = 0
        self.closed_frames = 0

        self.captured_frames = []
        self.failed_shops = []

    def toggle(self):
        self.running = not self.running
        self.state = "FIND_SHOPS" if self.running else "IDLE"

        self.close_attempts = 0
        self.open_attempts = 0
        self.closed_frames = 0

        print("Scanner:", self.state)

    def stop(self, reason):
        self.running = False
        self.state = reason
        print("Scanner:", reason)

    def park_mouse(self):
        pyautogui.moveTo(*PARK_POSITION)

    def open_shop(self, shop):
        x, y = shop["center"]

        pyautogui.moveTo(x, y)
        pyautogui.doubleClick(interval=0.05)

        self.park_mouse()

        self.deadline = time.monotonic() + OPEN_TIMEOUT
        self.state = "WAIT_OPEN"

    def close_shop(self, window):
        x, y = window["center"]

        pyautogui.moveTo(x, y)
        pyautogui.click()

        self.park_mouse()

        self.deadline = time.monotonic() + CLOSE_TIMEOUT
        self.state = "WAIT_CLOSE"

    def next_shop(self):
        self.index += 1

        self.close_attempts = 0
        self.open_attempts = 0
        self.closed_frames = 0

        self.deadline = time.monotonic() + SETTLE_TIME
        self.state = "SETTLE"

    def update(self, frame, shops, window):

        if not self.running:
            return

        now = time.monotonic()

        if self.state == "FIND_SHOPS":

            if window:
                return

            self.queue = sorted(
                shops,
                key=lambda s: (s["y"] // 100, s["x"])
            )

            self.index = 0
            self.captured_frames.clear()
            self.failed_shops.clear()

            self.park_mouse()

            print(f"Found {len(self.queue)} shops")

            self.state = "OPEN_NEXT"

        elif self.state == "OPEN_NEXT":

            if window:
                self.stop("UNEXPECTED_SHOP")
                return

            if self.index >= len(self.queue):

                print("Scan complete")
                print(f"Captured: {len(self.captured_frames)}")
                print(f"Failed: {len(self.failed_shops)}")

                self.stop("COMPLETE")
                return

            target = self.queue[self.index]

            nearby = [
                s for s in shops
                if abs(s["x"] - target["x"]) < 10
                and abs(s["y"] - target["y"]) < 10
            ]

            if not nearby:
                self.failed_shops.append(target)
                self.next_shop()
                return

            match = min(
                nearby,
                key=lambda s:
                    (s["x"] - target["x"]) ** 2
                    + (s["y"] - target["y"]) ** 2
            )

            self.open_shop(match)

        elif self.state == "WAIT_OPEN":

            if window:
                self.deadline = now + READ_DELAY
                self.state = "READ_SHOP"

            elif now >= self.deadline:

                if self.open_attempts < MAX_OPEN_RETRIES:

                    self.open_attempts += 1
                    print("Retrying shop")
                    self.state = "OPEN_NEXT"

                else:

                    print("Skipping shop")

                    self.failed_shops.append(
                        self.queue[self.index]
                    )

                    self.next_shop()

        elif self.state == "READ_SHOP":

            if not window:
                self.deadline = now + OPEN_TIMEOUT
                self.state = "WAIT_OPEN"
                return

            if now >= self.deadline:

                self.captured_frames.append(frame.copy())

                print(
                    f"Captured shop {self.index + 1}"
                    f" of {len(self.queue)}"
                )

                self.close_attempts = 0
                self.closed_frames = 0

                self.close_shop(window)

        elif self.state == "WAIT_CLOSE":

            if not window:

                self.closed_frames += 1

                if self.closed_frames >= 2:
                    self.next_shop()

                return

            self.closed_frames = 0

            if now >= self.deadline:

                if self.close_attempts < MAX_CLOSE_RETRIES:

                    self.close_attempts += 1

                    print(
                        f"Retrying close: "
                        f"{self.close_attempts}/"
                        f"{MAX_CLOSE_RETRIES}"
                    )

                    self.close_shop(window)

                else:
                    self.stop("CLOSE_FAILED")

        elif self.state == "SETTLE":

            if window:
                self.stop("UNEXPECTED_SHOP")
                return

            if now >= self.deadline:
                self.state = "OPEN_NEXT"
