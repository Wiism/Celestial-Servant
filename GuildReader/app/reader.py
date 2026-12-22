"""Find the movable guild panel, normalize it, and decode the visible rows."""

from pathlib import Path
import json, os, re, shutil, subprocess
from functools import lru_cache
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent
HEADER = cv.imdecode(np.fromfile(ROOT / "header.png", np.uint8), 0)
TAB = cv.imdecode(np.fromfile(ROOT / "tab.png", np.uint8), 0)
FONT = {
    c: np.array([list(map(int, row)) for row in rows], np.uint8)
    for c, rows in json.loads((ROOT / "font.json").read_text()).items()
}
COLUMNS = [(26, 204), (216, 338), (350, 418), (430, 570)]


class ScanError(Exception):
    pass


def score(image, ref):
    return float(cv.matchTemplate(image, ref, cv.TM_CCOEFF_NORMED)[0, 0])


def normalized(gray, box):
    x, y, w, h = box
    if x < 0 or y < 0 or x + w > gray.shape[1] or y + h > gray.shape[0]:
        return None
    panel = cv.resize(
        gray[y : y + h, x : x + w], (622, 654), interpolation=cv.INTER_AREA
    )
    if (
        score(panel[204:240, 16:574], HEADER) < 0.68
        or score(panel[50:88, 318:452], TAB) < 0.62
    ):
        return None
    return panel


def locate(gray, previous=None):
    if previous:
        found = normalized(gray, previous)
        if found is not None:
            return previous, found
    scales = (1, 0.5, 0.75, 1.25, 0.8, 1.5, 0.625, 0.9375, 2)
    for s in scales:
        if gray.shape[0] < round(654 * s) or gray.shape[1] < round(622 * s):
            continue
        ref = cv.resize(HEADER, None, fx=s, fy=s, interpolation=cv.INTER_AREA)
        matches = cv.matchTemplate(gray, ref, cv.TM_CCOEFF_NORMED)
        _, best, _, (x, y) = cv.minMaxLoc(matches)
        if best < 0.62:
            continue
        box = (x - round(16 * s), y - round(204 * s), round(622 * s), round(654 * s))
        panel = normalized(gray, box)
        if panel is not None:
            return box, panel
    raise ScanError("Guild tab not found. Show the full window on the main screen.")


def bitmap(gray):
    # Average each 2 by 2 logical pixel, then use the local ink intensity.
    small = cv.resize(gray, (gray.shape[1] // 2, 11), interpolation=cv.INTER_AREA)
    bg = float(np.percentile(small, 80))
    ink = float(small.min())
    if bg - ink < 22:
        return np.zeros_like(small), None
    mask = (small < (ink + bg) * 0.5).astype("uint8")
    return mask, int(np.median(small[mask != 0]))


def runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[0, mask.any(axis=0) * 1, 0]))
    return edges.reshape(-1, 2)


@lru_cache(4096)
def glyphs(bits, width, numeric):
    a = np.frombuffer(bits, np.uint8).reshape(11, width)
    # Adjacent letters can touch. Split only when every pixel matches.
    dp = {0: ""}
    for x in range(width):
        if x not in dp:
            continue
        for c, ref in FONT.items():
            if numeric and c not in "0123456789/":
                continue
            end = x + ref.shape[1]
            if end <= width and np.array_equal(a[:, x:end], ref):
                result = dp[x] + c
                if end not in dp or len(dp[end]) > len(result):
                    dp[end] = result
    return dp.get(width)


@lru_cache(1024)
def ocr(bits, width, numeric):
    binary = np.frombuffer(bits, np.uint8).reshape(11, width)
    img = cv.resize(
        np.pad(255 - binary * 255, 4), None, fx=5, fy=5, interpolation=cv.INTER_NEAREST
    )
    exe = shutil.which("tesseract") or os.getenv("TESSERACT_EXE")
    if not exe:
        for root in (
            os.getenv("ProgramFiles", ""),
            os.path.join(os.getenv("LOCALAPPDATA", ""), "Programs"),
        ):
            f = Path(root) / "Tesseract-OCR" / "tesseract.exe"
            if f.is_file():
                exe = str(f)
                break
    if not exe:
        return ""
    cmd = [exe, "stdin", "stdout", "--psm", "7"]
    if numeric:
        cmd += ["-c", "tessedit_char_whitelist=0123456789/"]
    try:
        r = subprocess.run(
            cmd,
            input=cv.imencode(".png", img)[1].tobytes(),
            capture_output=True,
            timeout=4,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return r.stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def text(mask, numeric=False):
    out = ""
    prev = None
    for l, r in runs(mask):
        if prev is not None and l - prev >= 4 and not numeric:
            out += " "
        ch = glyphs(mask[:, l:r].tobytes(), int(r - l), numeric)
        if ch is None:
            return ocr(mask.tobytes(), mask.shape[1], numeric), True
        out += ch
        prev = r
    return out, False


def counter(panel):
    mask, _ = bitmap(panel[124:146, 400:518])
    value, _ = text(mask, True)
    m = re.fullmatch(r"(\d{1,4})/(\d{1,4})", value.replace(" ", ""))
    if not m or not 0 < int(m[1]) <= int(m[2]):
        raise ScanError(
            "Cannot read the guild member counter. Keep the counter visible."
        )
    return int(m[1]), int(m[2])


def rows(panel):
    result = []
    for i in range(11):
        top = 258 + 36 * i
        cells = [bitmap(panel[top : top + 22, x:r]) for x, r in COLUMNS]
        if all(c[1] is None for c in cells):
            continue
        if cells[0][1] is None:
            raise ScanError("A name is covered or unreadable.")
        result.append(cells)
    return result


def signature(row):
    return row[0][0].tobytes()


def wizard_class(raw):
    # Capital I and lowercase l share one vertical stroke in this font.
    match = re.match(r"^wizard\s*\(\s*([ilf])", raw.strip(), re.I)
    if not match:
        return None
    if match[1].lower() == "f":
        return "Wizard (Fire/Poison)"
    return "Wizard (Ice/Lightning)"


def expand_class(raw):
    # Only expand a recognizable class prefix. Keep other classes unchanged.
    compact = re.sub(r"\s+", "", raw.casefold())
    prefix = compact.rstrip(".…")
    if "crossbowman".startswith(prefix) and (
        prefix.startswith("crossb") or (prefix == "cross" and prefix != compact)
    ):
        return "Crossbowman"
    return wizard_class(raw)


def read_row(row, config, at):
    values = {}
    for j, field in enumerate(("name", "class", "level", "rank")):
        raw, _ = text(row[j][0], j == 2)
        if j == 0:
            raw = raw.replace(" ", "")
        if j == 1 and raw.startswith("Wizard (l"):
            raw = "Wizard (I" + raw[9:]
        correction = config.get("corrections", {}).get(field, {}).get(raw)
        if correction:
            raw = str(correction)
        elif field == "class":
            raw = expand_class(raw) or raw
        if j == 2:
            raw = int(raw) if raw.isdigit() and 0 < int(raw) < 1000 else None
        values[field] = raw or None
    ink = row[0][1]
    state = "dark" if ink <= 60 else "gray" if ink >= 95 else "uncertain"
    online = config.get("status_by_text", {"dark": True, "gray": False}).get(state)
    values["online"] = online if isinstance(online, bool) else None
    values["last_seen_online"] = at if online is True else None
    return values
