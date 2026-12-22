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


def read(frame, center=None):
    boxes = rows(frame, center)
    lines = []
    for x, y, w, h in boxes:
        gray = cv.cvtColor(frame[y : y + h, x : x + w], cv.COLOR_BGR2GRAY)
        gray = cv.resize(gray, (324, 70), interpolation=cv.INTER_NEAREST)
        lines.extend([gray[2:34, 3:320], gray[36:70, 3:320]])
    words = ocr(lines)
    prices = ocr([cv.threshold(p, 120, 255, cv.THRESH_BINARY)[1] for p in lines[1::2]])
    results = []
    for i, box in enumerate(boxes):
        name, price = words[2 * i : 2 * i + 2]

        def parse(s):
            m = re.fullmatch(
                r"([1-9]\d*)\s*for\s*([1-9]\d{0,2}(?:,\d{3})*)\s*mes[oa]s?", s, re.I
            )
            if m:
                return int(m[1]), int(m[2].replace(",", ""))

        p = parse(price)
        results.append((box, name, p if p and p == parse(prices[i]) else None, price))
    return results


def grade_hint(frame, row):
    """Use the icon beside the known Greater earring in the supplied sample."""
    (x, y, w, h), name, price, text = row
    if not re.search(r"scroll?[: ]*(?:\.{2,}|…)$", name, re.I):
        return row
    edge = x - round(w * 75 / 324)
    if edge < 0:
        return row
    icon = cv.resize(frame[y : y + h, edge:x], (75, 70), interpolation=cv.INTER_NEAREST)
    ref = cv.imread(str(Path(__file__).with_name("sample.png")))
    if ref is None:
        return row
    score = cv.matchTemplate(icon, ref[12:56, 9:67], cv.TM_CCOEFF_NORMED).max()
    if score < 0.98:
        return row
    guessed = re.sub(r"scroll?[: ]*(?:\.{2,}|…)$", "Scroll: Greater", name, flags=re.I)
    print("Gold icon suggests", guessed, flush=True)
    return row[0], guessed, price, text
