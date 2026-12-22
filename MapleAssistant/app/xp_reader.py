"""Decode the game's EXP text using a 1280 by 720 reference grid."""

import cv2 as cv
import numpy as np
from functools import lru_cache


def region(w, h):
    return (
        round(w * 700 / 1280),
        round(h * 690 / 720),
        round(w * 800 / 1280),
        round(h * 710 / 720),
    )


def mask(rows, width):
    return ((np.array(rows)[:, None] >> np.arange(width - 1, -1, -1)) & 1).astype(
        "uint8"
    )


DIGITS = np.stack(
    [
        mask(g, 5)
        for g in [
            [14, 17, 17, 17, 17, 17, 14],
            [4, 12, 4, 4, 4, 4, 4],
            [14, 17, 1, 2, 4, 8, 31],
            [14, 17, 1, 6, 1, 17, 14],
            [2, 6, 10, 18, 31, 2, 2],
            [31, 16, 16, 14, 1, 17, 14],
            [14, 17, 16, 30, 17, 17, 14],
            [31, 1, 1, 1, 2, 4, 4],
            [14, 17, 17, 14, 17, 17, 14],
            [14, 17, 17, 15, 1, 17, 14],
        ]
    ]
)
PERCENT = mask([33, 82, 36, 8, 18, 37, 66], 7)


@lru_cache(None)
def positions(n):
    start = 6
    xs = []
    for index in range(n):
        if index and (n - index) % 3 == 0:
            start += 5
        xs.append(start)
        start += 6
    return xs, start + 6


def read_xp(crop):
    image = cv.resize(crop, (100, 20), interpolation=cv.INTER_AREA)[2:9]
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    # Try the most common layouts first. Infer field widths from the percent symbol.
    for cutoff in (146, 128, 164):
        bits = (gray > cutoff).astype("uint8")
        for n in (6, 5, 7, 4, 3, 2, 1, 8):
            xs, first = positions(n)
            for whole in (2, 1):
                dot = first + 6 * whole
                end = dot + 16
                if (
                    end + 7 > 100
                    or np.count_nonzero(bits[:, end : end + 7] != PERCENT) > 3
                ):
                    continue
                offsets = (
                    xs + [first + 6 * i for i in range(whole)] + [dot + 4, dot + 10]
                )
                samples = np.stack([bits[:, x : x + 5] for x in offsets])
                scores = np.count_nonzero(samples[:, None] != DIGITS, axis=(2, 3))
                best = np.argmin(scores, axis=1)
                if (
                    scores.min(axis=1).max() > 2
                    or (np.sort(scores, axis=1)[:, 1] == scores.min(axis=1)).any()
                ):
                    continue
                text = "".join(map(str, best))
                xp = int(text[:n])
                pct = int(text[n:]) / 100
                if (n == 1 or text[0] != "0") and (pct > 0 or xp < 1000):
                    return xp, pct
    return None
