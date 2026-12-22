"""Read the movable inventory balance on demand. No images are written to disk."""
import os
import re
import subprocess

import cv2 as cv
import numpy as np

from scroll_reader import engine


def crop(screen):
    """Take one primary display snapshot on the Qt thread when F6 is pressed."""
    from PySide6.QtGui import QImage

    img = screen.grabWindow(0).toImage().convertToFormat(QImage.Format_RGB888)
    if img.isNull():
        return None
    rows = np.frombuffer(img.bits(), dtype=np.uint8).reshape(
        img.height(), img.bytesPerLine()
    )
    return rows[:, :img.width() * 3].reshape(img.height(), img.width(), 3).copy()


# Five pixel high lettering to the right of the inventory balance.
LABEL = np.array([
    [c == "#" for c in row] for row in (
        "#...#.#####..####..###...####",
        "##.##.#.....#.....#...#.#....",
        "#.#.#.####...###..#...#..###.",
        "#...#.#.........#.#...#.....#",
        "#...#.#####.####...###..####.",
    )
], dtype=np.uint8) * 255


def locate(rgb):
    """Use the field dimensions to derive UI scale, independent of display size."""
    gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    white = cv.threshold(gray, 217, 255, cv.THRESH_BINARY)[1]
    contours = cv.findContours(white, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]
    match = None
    for contour in contours:
        x, y, w, h = cv.boundingRect(contour)
        if h < 11 or not 9.0 < w / h < 12.0:
            continue
        if cv.contourArea(contour) < w * h * 0.82:
            continue
        scale = w / 228
        left, right = x - round(29 * scale), x + w + round(58 * scale)
        if left < 0 or right > gray.shape[1]:
            continue
        coin = cv.resize(rgb[y:y+h, left:x], (29, 22), interpolation=cv.INTER_AREA)
        r, g, b = cv.split(coin)
        gold = (r > 155) & (g > 100) & (b < 120) & (r > b.astype(int) + 80)
        if not 0.09 < gold.mean() < 0.57:
            continue
        label = cv.resize(gray[y:y+h, x+w:right], (36, 14), interpolation=cv.INTER_AREA)
        score = cv.minMaxLoc(cv.matchTemplate(label, LABEL, cv.TM_CCOEFF_NORMED))[1]
        if score < 0.42:
            continue
        if match is not None:
            return None
        match = gray[y:y+h, x:x+w].copy()
    return match


def _read(src):
    out = subprocess.run(
        [engine(), "stdin", "stdout", "--psm", "7", "-c",
         "tessedit_char_whitelist=0123456789,"],
        input=cv.imencode(".png", src)[1].tobytes(),
        capture_output=True,
        timeout=4,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    s = out.stdout.decode().strip()
    if out.returncode or not re.fullmatch(r"(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)", s):
        return None
    return int(s.replace(",", ""))


def decode(image):
    if image is None or not image.size:
        return None
    field = locate(image)
    del image
    if field is None:
        return None
    h, w = field.shape
    # Reject blank and obscured fields. The amount is always right aligned.
    ink = np.flatnonzero((field < 115).any(axis=0))
    if not ink.size or ink[0] < w * 0.27 or ink[-1] < w * 0.91:
        return None
    if np.mean(field > 195) < 0.72:
        return None
    values = []
    for height in (44, 66, 55):
        src = cv.resize(field, (round(w * height / h), height), interpolation=cv.INTER_CUBIC)
        value = _read(src)
        if value is not None:
            if values and value != values[0]:
                return None
            values.append(value)
            if len(values) == 2:
                return value
    return None
