"""Read the sample or a saved screenshot. No mouse, keyboard or network access."""

import sys, time
from pathlib import Path
import cv2
from scroll_reader import read, grade_hint
from scroll_market import load, compare

base = Path(__file__).resolve().parent
cfg = load(base / "scroll_settings.json", {})
world = cfg["world"]
sample = len(sys.argv) == 1
items = (
    load(base / f"scroll_seed_{world}.json", {})
    if sample
    else load(base / f"scroll_prices_{world}.json", {})
)
frame = cv2.imread(str(base / "sample.png" if sample else sys.argv[1]))
if frame is None:
    raise SystemExit("Cannot read screenshot")
now = max((v["at"] for v in items.values()), default=0) if sample else time.time()
print("Historical sample only, December 15 export" if sample else "Local prices only")
for k, n in load(base / "scroll_catalog.json", {}).items():
    items.setdefault(k, {"name": n or "", "at": 0, "prices": []})
for row in read(frame):
    checked = grade_hint(frame, row) if cfg.get("infer_gold_greater") else row
    deal, msg = compare(checked, items, cfg, now)
    print(row[1], row[3], "=>", msg)
