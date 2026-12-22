import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
import cv2 as cv
from scroll_reader import read, rows, grade_hint, icon_left
from scroll_values import value


def region(w, h):
    return round(w * 0.28), round(h * 0.30), round(w * 0.49), round(h * 0.75)


class Reader:
    def __init__(self, w, h):
        self.rect = region(w, h)
        x, y, r, b = self.rect
        self.screen = (w, h)
        self.cx, self.cy = round(0.4375 * w) - x, round(0.342 * h) - y
        template = cv.imread(str(Path(__file__).with_name("leave_store.png")))
        if template is None:
            raise FileNotFoundError("leave_store.png")
        self.templates = [template]
        ratio = w / 2560
        if abs(ratio - 1) > 0.02:
            self.templates.append(
                cv.resize(
                    template, None, fx=ratio, fy=ratio, interpolation=cv.INTER_AREA
                )
            )
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.cache = OrderedDict()
        self.job = None
        self.last_ms = 0
        self.state = "Ready"
        self.previous = None

    def anchor(self, frame):
        x, y = self.cx, self.cy
        for tpl in self.templates:
            h, w = tpl.shape[:2]
            left = max(0, x - w // 2 - 32)
            top = max(0, y - h // 2 - 24)
            area = frame[top : y + h // 2 + 25, left : x + w // 2 + 33]
            if area.shape[0] < h or area.shape[1] < w:
                continue
            _, score, _, (a, b) = cv.minMaxLoc(
                cv.matchTemplate(area, tpl, cv.TM_CCOEFF_NORMED)
            )
            if score >= 0.80:
                return left + a + w // 2, top + b + h // 2
        return None

    def process(self, frame, items, settings, limits):
        # A completed job only populates the cache. Current pixels select the labels.
        if self.job and self.job.done():
            self.memo = None
            self.last_ms = (time.perf_counter() - self.started) * 1000
            for key, raw in zip(self.keys, self.job.result()):
                self.cache[key] = raw[1:]
            while len(self.cache) > 128:
                self.cache.popitem(last=False)
            self.job = None
        center = self.anchor(frame)
        if center is None:
            self.previous = None
            self.state = "Waiting for shop"
            return []
        # Skip segmentation when nothing in the inventory has changed.
        area = frame[center[1] + 12 :]
        if (
            self.previous is None
            or self.center != center
            or cv.norm(self.previous, area, cv.NORM_INF) != 0
        ):
            self.memo = None
            self.previous = area.copy()
            self.center = center
            self.visible = []
            for box in rows(frame, center):
                x, y, w, h = box
                key = (w, h, frame[y : y + h, icon_left(x, w) : x + w].tobytes())
                self.visible.append((box, key))
        token = (id(items), limits["green_above_percent"], int(time.time()))
        if self.memo == token:
            return self.output
        pending = {}
        output = []
        now = time.time()
        for box, key in self.visible:
            if key not in self.cache:
                pending[key] = box
                continue
            self.cache.move_to_end(key)
            raw = (box, *self.cache[key])
            checked = grade_hint(frame, raw, items)
            v = value(checked, items, settings, limits, now, checked != raw)
            if v:
                x, y, w, h = box
                v["box"] = (x + self.rect[0], y + self.rect[1], w, h)
                output.append(v)
        if pending and self.job is None:
            self.keys = list(pending)
            self.started = time.perf_counter()
            self.job = self.pool.submit(read, frame.copy(), list(pending.values()))
        self.state = "Reading" if pending else f"{len(output)} scrolls"
        self.memo = token
        self.output = output
        return output
