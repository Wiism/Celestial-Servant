"""Merge overlapping views and publish the latest complete roster."""

from datetime import datetime, timezone
from pathlib import Path
import json, os, re
from reader import ScanError, rows, read_row, signature, counter


def now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def write(path, data):
    temp = path.with_suffix(".tmp")
    try:
        temp.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def settings(home):
    path = home / "settings.json"
    if not path.exists():
        previous = home.parent / "GuildReader" / "settings.json"
        data = {
            "guild": "Celestial",
            "scroll_rate": 4,
            "scroll_wait_ms": 160,
            "corrections": {"name": {}, "class": {}, "rank": {}},
        }
        data.update(load(previous))
        if data.get("status_by_text") == {"dark": True, "gray": False}:
            data.pop("status_by_text")
        write(path, data)
    return load(path)


def prior_times(path, guild):
    # Read the current roster first. The older files are needed only for migration.
    times = {}

    def remember(name, stamp):
        if name and stamp:
            key = name.casefold()
            times[key] = max(times.get(key, ""), stamp)

    def import_roster(data):
        if data.get("guild") == guild:
            for m in data.get("members", []):
                remember(m.get("name"), m.get("last_seen_online"))

    current = load(path)
    import_roster(current)
    if "scanned_at" not in current:
        old = path.parent.parent.parent / "GuildReader" / "output"
        for folder in {old, path.parent}:
            if folder != path.parent:
                import_roster(load(folder / "guild_members.json"))
            for name, stamp in load(folder / "last_seen.json").get(guild, {}).items():
                remember(name, stamp)
    return times


class Scan:
    def __init__(self, config):
        self.config = config
        self.expected = None
        self.capacity = None
        self.stack = []
        self.keys = []
        self.pages = 0
        self.error = None

    def add(self, panel, observed=None):
        n, capacity = counter(panel)
        if self.expected is None:
            self.expected, self.capacity = n, capacity
        if n != self.expected or capacity != self.capacity:
            raise ScanError("Roster count changed during the scan. Scan again.")
        page = rows(panel)
        ids = [signature(row) for row in page]
        if not ids:
            raise ScanError("No member rows found.")
        overlap = 0
        if self.keys:
            for size in range(min(len(ids), len(self.keys)), 0, -1):
                if self.keys[-size:] == ids[:size]:
                    overlap = size
                    break
            if not overlap:
                raise ScanError("The list jumped too far or changed order. Scan again.")
        if len(ids) == overlap:
            return 0
        stamp = observed or now()
        self.stack.extend((row, stamp) for row in page[overlap:])
        self.keys.extend(ids[overlap:])
        self.pages += 1
        if len(self.stack) > n:
            raise ScanError("More rows than expected. Check for a change in sorting.")
        return len(ids) - overlap

    @property
    def reached_target(self):
        return self.expected is not None and len(self.stack) == self.expected

    def save(self, folder):
        if self.error or not self.reached_target:
            raise ScanError(self.error or "Roster incomplete.")
        folder = Path(folder)
        path = folder / "guild_members.json"
        guild = self.config["guild"]
        members = [read_row(row, self.config, stamp) for row, stamp in self.stack]
        names = set()
        for entry in members:
            key = (entry["name"] or "").casefold()
            if not re.fullmatch(r"[a-z0-9]+", key) or key in names:
                raise ScanError(
                    "Unreadable or duplicate name. Check the roster and rescan."
                )
            names.add(key)
        last = prior_times(path, guild)
        for entry in members:
            old = last.get(entry["name"].casefold())
            if old and old > (entry["last_seen_online"] or ""):
                entry["last_seen_online"] = old
        data = {
            "guild": guild,
            "scanned_at": now(),
            "member_count": len(members),
            "online_count": sum(m["online"] is True for m in members),
            "members": members,
        }
        folder.mkdir(parents=True, exist_ok=True)
        write(path, data)
        print(
            f"Saved {len(members)} members, {data['online_count']} online.\n{path}",
            flush=True,
        )
        return data
