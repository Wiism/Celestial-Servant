import shutil, subprocess, re, csv, io, os
from pathlib import Path
import cv2 as cv
import numpy as np


def engine():
    path = shutil.which("tesseract") or os.environ.get("TESSERACT_EXE")
    if path:
        return path
    for root in [
        os.getenv("ProgramFiles"),
        os.getenv("LOCALAPPDATA", "") + "/Programs",
    ]:
        exe = Path(root or ".") / "Tesseract-OCR" / "tesseract.exe"
        if exe.is_file():
            return str(exe)
    raise RuntimeError("Install Tesseract OCR with English data and restart.")


def rows(frame, center=None):
    x0, y0 = 0, 0
    crop = frame
    if center:
        x, y = center
        x0, y0 = max(0, x - 550), max(0, y + 12)
        crop = frame[y0 : y + 960, x0 : x + 150]
    if not crop.size:
        return []
    mask = cv.inRange(crop, (218, 209, 195), (236, 225, 214))
    parts = cv.connectedComponentsWithStats(mask)[2][1:].tolist()
    result = []
    for a, b, w, h, area in parts:
        if not (135 <= w <= 520 and 4.25 < w / h < 5.05 and area > 0.42 * w * h):
            continue
        u, v = a + x0, b + y0
        if center and not (0.48 < (x - u) / w < 0.91 and 0.05 < (v - y) / w < 1.6):
            continue
        result.append((u, v, w, h))
    return sorted(result, key=lambda r: r[1])


def ocr(lines):
    if not lines:
        return []
    sheet = np.full((len(lines) * 54, 360), 255, np.uint8)
    for i, line in enumerate(lines):
        h, w = line.shape
        sheet[i * 54 + 10 : i * 54 + 10 + h, 10 : 10 + w] = line
    data = subprocess.run(
        [engine(), "stdin", "stdout", "-l", "eng", "--psm", "6", "tsv"],
        input=cv.imencode(".png", sheet)[1].tobytes(),
        capture_output=True,
        timeout=10,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    out = [[] for _ in lines]
    for r in csv.DictReader(
        io.StringIO(data.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE
    ):
        if r["level"] == "5" and r["text"]:
            out[int(r["top"]) // 54].append(r["text"])
    return [" ".join(row) for row in out]


def read(frame, boxes):
    lines = []
    for x, y, w, h in boxes:
        gray = cv.cvtColor(frame[y : y + h, x : x + w], cv.COLOR_BGR2GRAY)
        gray = cv.resize(gray, (324, 70), interpolation=cv.INTER_NEAREST)
        lines.extend([gray[2:34, 3:320], gray[36:70, 3:320]])
    extra = [cv.threshold(p, 120, 255, cv.THRESH_BINARY)[1] for p in lines[1::2]]
    words = ocr(lines + extra)
    prices = words[len(lines) :]
    results = []
    for i, box in enumerate(boxes):
        name, price = words[2 * i : 2 * i + 2]

        def parse(s):
            m = re.fullmatch(
                r"([1-9]\d*)\s*[fti]or\s*([1-9]\d{0,2}(?:,\d{3})*)\s*mes[oa]s?", s, re.I
            )
            if m:
                return int(m[1]), int(m[2].replace(",", ""))

        p = parse(price)
        results.append((box, name, p if p and p == parse(prices[i]) else None, price))
    return results


def icon_left(x, w):
    return max(0, x - round(w * 75 / 324))


def icon_grade(frame, box):
    """Classify the paper, ignoring outlines, the shadow and quantity text."""
    x, y, w, h = box
    left = icon_left(x, w)
    if x - left < w * 0.22:
        return None
    icon = cv.resize(frame[y : y + h, left:x], (75, 70), interpolation=cv.INTER_NEAREST)
    hsv = cv.cvtColor(icon, cv.COLOR_BGR2HSV)
    hue, sat, val = cv.split(hsv[16:44, 29:52])
    colored = (sat >= 60) & (val >= 100)
    if np.mean(colored & (hue >= 15) & (hue <= 32)) > 0.56:
        return "Greater"
    if np.mean(colored & (hue <= 13)) > 0.56:
        return "Intermediate"
    if np.mean((sat >= 38) & (val >= 75) & (hue >= 87) & (hue <= 129)) > 0.56:
        return "Lesser"
    # A black scroll must have dark paper, light surroundings and a scroll outline.
    if np.mean((val < 110) & ((sat < 110) | (val < 50))) < 0.62:
        return None
    if np.mean(hsv[4:38, 4:15, 2] > 155) < 0.70:
        return None
    ref = cv.imread(str(Path(__file__).with_name("sample.png")), cv.IMREAD_GRAYSCALE)
    if ref is None:
        return None
    outline = (ref[12:54, 9:67] < 45).astype(np.uint8)
    dark = cv.dilate((hsv[:, :, 2] < 70).astype(np.uint8), np.ones((3, 3), np.uint8))
    if np.mean(dark) > 0.65 or np.std(val) < 5:
        return None
    score = cv.matchTemplate(dark, outline, cv.TM_CCORR).max() / max(
        1, int(outline.sum())
    )
    return "Chaos" if score > 0.66 else None


def grade_hint(frame, row, items=None):
    box, name, price, text = row
    # Never override an explicit grade or a readable grade prefix.
    suffix = r"\bscroll?\s*(?::\s*)?(?:\.{2,}|…)?\s*$"
    if re.search(suffix, name, re.I):
        grade = icon_grade(frame, box)
        if grade:
            return (
                box,
                re.sub(suffix, "Scroll: " + grade, name, flags=re.I),
                price,
                text,
            )
        return row

    # Long names can lose the entire word Scroll. Require an icon and one catalog match.
    if (
        not items
        or not re.search(r"(?:\.{2,}|…)\s*$", name)
        or "scroll" in name.lower()
    ):
        return row
    from scroll_market import norm

    prefix = norm(name)
    if len(prefix) < 8:
        return row
    grade = icon_grade(frame, box)
    if not grade:
        return row
    matches = []
    for entry in items.values():
        full = entry.get("name") or ""
        key = norm(full)
        if key.startswith(prefix) and key.endswith("scroll" + grade.lower()):
            matches.append(full)
    if len(matches) == 1:
        return box, matches[0], price, text
    return row
