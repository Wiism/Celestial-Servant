"""Validate the local snapshot without making network requests."""

from pathlib import Path
from collections import Counter
import time
from scroll_market import Market, source

if __name__ == "__main__":
    m = Market(Path(__file__).resolve().parent)
    now = time.time()
    sources = Counter(
        source(v, m.settings, now) for v in m.items.values() if v.get("name")
    )
    print(m.world, m.status)
    print("Ten sale histories:", sources["history"])
    print("Displayed price references:", sources["snapshot"])
    print("Ready for alerts:", m.available())
    print("Minimum discount:", m.settings["minimum_discount_percent"], "%")
    print("Maximum reference age:", m.settings["max_cache_minutes"], "minutes")
    if not m.available():
        print("Check export time, world, data flags and filename.")
