import html
import json, time, re, statistics, threading
from datetime import datetime, timezone
from pathlib import Path


def load(path, default):
    return (
        json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else default
    )


def stamp(v):
    try:
        n = float(v)
        return n / 1000 if n > 1e11 else n
    except (ValueError, TypeError):
        try:
            d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
        except ValueError:
            return 0


def summary(data, now):
    recent = []
    for sale in data["sales"]:
        if not isinstance(sale, dict):
            continue
        t = stamp(sale.get("time"))
        try:
            p = int(str(sale["price"]).replace(",", ""))
        except (KeyError, ValueError):
            continue
        if 0 < t <= now and p > 0:
            recent.append((t, p))
    recent.sort(key=lambda a: a[0], reverse=True)
    prices = [p for t, p in recent[:10]]
    return prices


def norm(name):
    return re.sub("[^a-z0-9]", "", name.casefold())


def resolve(name, items):
    key = norm(name)
    if "scroll" not in key:
        return None
    if name.rstrip().endswith((".", "…")):
        if not key.split("scroll", 1)[1]:
            return None
        ids = [k for k, v in items.items() if norm(v["name"]).startswith(key)]
    else:
        ids = [k for k, v in items.items() if norm(v["name"]) == key]
    return ids[0] if len(ids) == 1 else None


def source(item, settings, now):
    if item.get("in_snapshot") is False:
        return None
    age_limit = settings.get("max_cache_minutes", 120) * 60
    if (
        len(item.get("prices", [])) == 10
        and all(p > 0 for p in item["prices"])
        and 0 <= now - item.get("at", 0) <= age_limit
    ):
        return "history"
    if (
        item.get("in_snapshot")
        and item.get("displayed_price", 0) > 0
        and (not item.get("low_data", True) or settings.get("allow_low_data", False))
        and 0 <= now - item.get("snapshot_time", 0) <= age_limit
    ):
        return "snapshot"
    return None


def compare(row, items, settings, now):
    box, name, price, text = row
    key = resolve(name, items)
    if not key:
        return None, "unknown or ambiguous"
    item = items[key]
    if not price:
        return None, "uncertain price"
    qty, ask = price
    if qty != 1:
        mode = settings.get("unit_price_mode", "single")
        if mode == "bundle":
            ask = ask / qty
        elif mode != "each":
            return None, "bundle skipped"
    if qty <= 0 or ask <= 0:
        return None, "invalid price"
    basis = source(item, settings, now)
    if basis is None:
        return None, "outside selection, low data or expired"
    if basis == "snapshot":
        ref = item["displayed_price"]
        pct = 100 * (ref - ask) / ref
        label = "below" if pct >= 0 else "above"
        details = f'{item["name"]} | {ask:,.0f} each | {abs(pct):.1f}% {label} snapshot {ref:,}'
        if pct >= settings["minimum_discount_percent"]:
            return (box, details, pct), details
        return None, details
    prices = item["prices"]
    median = statistics.median(prices)
    mean = statistics.mean(prices)
    dm = 100 * (median - ask) / median
    da = 100 * (mean - ask) / mean
    details = f'{item["name"]}  {ask:,.0f} each  |  {abs(dm):.1f}% {"below" if dm>=0 else "above"} median {median:,.0f}  |  {abs(da):.1f}% {"below" if da>=0 else "above"} avg {mean:,.0f}'
    if min(dm, da) >= settings["minimum_discount_percent"]:
        return (box, details, min(dm, da)), details
    return None, details


class Market:
    def __init__(self, base):
        self.base = base
        self.settings = load(base / "scroll_settings.json", {})
        self.world = self.settings["world"]
        assert re.fullmatch(r"[A-Za-z0-9 _]+", self.world)
        assert 0 < self.settings["minimum_discount_percent"] < 100
        self.path = base / f"scroll_prices_{self.world}.json"
        self.items = load(self.path, load(base / f"scroll_seed_{self.world}.json", {}))
        self.stop = threading.Event()
        self.manual = threading.Event()
        self.status = "Starting"
        self.blocked_until = 0
        self.refresh()

    def save(self):
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.items, indent=2), encoding="utf-8")
        temp.replace(self.path)

    def import_data(self):
        data = load(self.base / "meso-market-cache.json", {})
        catalog = load(self.base / "basil_links.json", {})
        table = self.base / "scroll_rows.txt"
        if table.is_file():
            for row in table.read_text(encoding="utf-8-sig").split("<tr "):
                found = re.search('data-id="(basil:[0-9]+)"', row)
                title = re.search('data-caliper="main_name"[^>]*title="(.*?)"', row)
                if found and title and "Scroll" in title[1]:
                    catalog[html.unescape(title[1])] = found[1]
        categories = dict(data.get("categories", []))
        cache = {}
        for raw, v in data.get("cache", []):
            world, k = json.loads(raw)
            if world != self.world:
                continue
            cache[k] = v
            d = v.get("data", {})
            if (
                isinstance(d, dict)
                and isinstance(d.get("name"), str)
                and categories.get(k) == "Scrolls"
            ):
                catalog[d["name"]] = k
        for _, rec in data.get("observed", []):
            row = rec.get("row", {})
            if rec.get("world") == self.world and row.get("item") and row.get("id"):
                if (row.get("category") or categories.get(row["id"])) in (
                    None,
                    "",
                    "Scrolls",
                ):
                    catalog[row["item"]] = row["id"]
        items = self.items.copy()
        for k, name in load(self.base / "scroll_catalog.json", {}).items():
            if re.fullmatch("basil:[0-9]+", k):
                items.setdefault(k, {"name": name or "", "at": 0, "prices": []})
                if name:
                    items[k] = dict(items[k], name=name)
        for name, k in catalog.items():
            if (
                not isinstance(k, str)
                or "scroll" not in name.casefold()
                or name.endswith((".", "…"))
            ):
                continue
            k = k.rsplit("/", 1)[-1].removesuffix(".json").replace("basil_", "basil:")
            if re.fullmatch("basil:[0-9]+", k):
                items[k] = {**items.get(k, {"prices": [], "at": 0}), "name": name}
        for k, v in cache.items():
            if (
                k in items
                and stamp(v.get("at")) > items[k]["at"]
                and isinstance(v.get("data", {}).get("sales"), list)
            ):
                items[k] = dict(
                    items[k], prices=summary(v["data"], time.time()), at=stamp(v["at"])
                )
        path = self.base / "scroll_snapshot.json"
        if path.exists():
            snap = load(path, {})
            if (
                snap.get("world") != self.world
                or snap.get("format") != "scroll_snapshot_v1"
            ):
                raise ValueError("Check snapshot world and format")
            when = stamp(snap["exported_at"])
            if not when > 0 or not isinstance(snap["items"], list):
                raise ValueError("Invalid export date or items")
            items = {k: dict(v, in_snapshot=False) for k, v in items.items()}
            for row in snap["items"]:
                k = row["id"]
                if (
                    not re.fullmatch("basil:[0-9]+", k)
                    or "scroll" not in row["name"].lower()
                ):
                    continue
                item = dict(items.get(k, {"at": 0, "prices": []}))
                item.update(
                    name=row["name"],
                    displayed_price=int(row["displayed_price"]),
                    displayed_at=snap["exported_at"],
                    in_snapshot=True,
                    snapshot_time=when,
                    low_data=row.get("low_data") is not False,
                    sales_count=row.get("sales_count"),
                )
                items[k] = item
            self.status = f'Local | {len(snap["items"])} snapshot rows'
        else:
            items = {
                k: {a: b for a, b in v.items() if a != "in_snapshot"}
                for k, v in items.items()
            }
            self.status = "Local | No snapshot"
        self.items = items
        self.save()

    def available(self):
        now = time.time()
        return sum(
            bool(v["name"]) and source(v, self.settings, now) is not None
            for v in self.items.values()
        )

    def refresh(self):
        try:
            self.import_data()
        except Exception as exc:
            self.status = "Local import failed"
            print(self.status, exc)

    def run(self):
        while not self.stop.is_set():
            if self.manual.wait(0.5):
                self.manual.clear()
                self.refresh()
