import json
import statistics
from scroll_market import resolve, source


def margins(path):
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    if not 0 <= d["green_above_percent"] <= 99:
        raise ValueError("Choose a green cutoff from 0 to 99")
    return d


def adjust(path, settings, key):
    n = "green_above_percent"
    settings[n] = min(99, max(0, settings[n] + (1 if key == "f4" else -1)))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    tmp.replace(path)


def value(row, items, settings, limits, now, estimated=False):
    box, name, price, _ = row
    k = resolve(name, items)
    if not k and "scrol" not in name.lower():
        return None
    item = items.get(k, {})
    basis = source(item, settings, now)
    v = dict(
        box=box,
        name=item.get("name", name),
        tone="gray",
        top="Unknown scroll",
        bottom="No reliable match",
        pct=None,
    )
    if not k:
        return v
    if basis == "history":
        ref = min(statistics.median(item["prices"]), statistics.mean(item["prices"]))
        label = "Last 10"
    elif basis == "snapshot":
        ref = item["displayed_price"]
        label = "Market"
    else:
        ref = item.get("displayed_price")
        v["top"] = "Market unavailable"
        v["bottom"] = "Missing or expired"
        if item.get("in_snapshot") is False:
            v["bottom"] = "Outside filter"
        elif ref and item.get("in_snapshot"):
            v["top"] = f"Reference {ref:,}"
            v["bottom"] = (
                "Low data" if item.get("low_data") else "Expired or invalid date"
            )
        return v
    v["top"] = f"{label} {ref:,.0f}" + (
        "  " + name.rsplit(":", 1)[-1].strip() + "*" if estimated else ""
    )
    if not price or min(price) <= 0:
        v["bottom"] = "Check asking price"
        return v
    qty, ask = price
    if qty != 1:
        mode = settings.get("unit_price_mode", "single")
        if mode == "bundle":
            ask /= qty
        elif mode != "each":
            v["bottom"] = "Check bundle price"
            return v
    pct = 100 * (ref - ask) / ref
    relation = "above" if pct < 0 else "below"
    delta = f"{abs(pct):.1f}% {relation}" if pct else "at market"
    tone = (
        "red"
        if pct < 0
        else "green" if pct > limits["green_above_percent"] else "yellow"
    )
    v.update(
        tone=tone,
        pct=pct,
        bottom=f"{ask:,.0f}   {delta}",
    )
    return v
