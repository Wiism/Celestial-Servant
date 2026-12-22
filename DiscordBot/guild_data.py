"""Portable GuildReader data layer. No game or Discord libraries required."""

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class RosterError(ValueError):
    pass


def roster_path():
    custom = os.getenv("ROSTER_PATH", "").strip()
    if custom:
        return ROOT / Path(custom).expanduser()
    local = ROOT / "data" / "guild_members.json"
    sibling = ROOT.parent / "GuildReader" / "output" / "guild_members.json"
    return local if not sibling.parent.parent.exists() else sibling


def timestamp(value):
    if not isinstance(value, str):
        raise RosterError("Invalid scan timestamp.")
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise RosterError("Scan timestamps must include a time zone.")
    return t.astimezone(timezone.utc)


@dataclass(frozen=True)
class Member:
    name: str
    job: str
    rank: str
    level: int | None
    online: bool | None
    seen: datetime | None


@dataclass(frozen=True)
class Roster:
    name: str
    scanned: datetime
    members: tuple[Member, ...]

    @property
    def online(self):
        return sum(p.online is True for p in self.members)

    def get(self, name):
        return next(
            (m for m in self.members if m.name.casefold() == name.strip().casefold()),
            None,
        )

    def ages(self):
        return (datetime.now(timezone.utc) - self.scanned).total_seconds()

    def counts(self, field):
        return Counter(getattr(p, field) for p in self.members).most_common()

    def select(
        self,
        mode="roster",
        days=7,
        job=None,
        rank=None,
        level_min=1,
        level_max=999,
        sort="name",
    ):
        if not 1 <= days <= 3650 or level_min > level_max:
            raise RosterError("Check the day or level range.")
        # Anchor inactivity to the latest successful scan, never the wall clock.
        cutoff = self.scanned - timedelta(days=days)
        result = []
        for m in self.members:
            if mode == "online" and m.online is not True:
                continue
            if mode == "unseen" and (m.seen is not None or m.online is True):
                continue
            if mode == "inactive" and not (
                m.online is False and m.seen and m.seen <= cutoff
            ):
                continue
            if job and job.strip().casefold() != m.job.casefold():
                continue
            if rank and rank.strip().casefold() != m.rank.casefold():
                continue
            if (level_min, level_max) != (1, 999) and (
                m.level is None or not level_min <= m.level <= level_max
            ):
                continue
            result.append(m)

        def key(m):
            if mode == "inactive":
                return (m.seen, m.name.casefold())
            return (
                {
                    "level": -(m.level or 0),
                    "class": m.job.casefold(),
                    "rank": m.rank.casefold(),
                    "seen": -m.seen.timestamp() if m.seen else 0,
                }.get(sort, 0),
                m.name.casefold(),
            )

        return sorted(result, key=key)


def label(value):
    if value is None:
        return "Unknown"
    if (
        not isinstance(value, str)
        or not 1 <= len(value.strip()) <= 60
        or not value.isprintable()
    ):
        raise RosterError("Check the class, guild and rank labels in the roster.")
    return value.strip()


def parse(d):
    if d.get("complete") is False or d.get("source") == "screenshot":
        raise RosterError(
            "This is a preview or incomplete scan. Use the live GuildReader output."
        )
    guild = label(d["guild"])
    if guild.casefold() != os.getenv("MAPLE_GUILD", "Celestial").strip().casefold():
        raise RosterError("Unexpected guild. Check MAPLE_GUILD and the roster file.")
    t = timestamp(d["scanned_at"])
    if t > datetime.now(timezone.utc) + timedelta(minutes=5):
        raise RosterError("Scan time is in the future. Check the scanner clock.")
    if (
        not isinstance(d["members"], list)
        or not d["members"]
        or d["member_count"] != len(d["members"])
    ):
        raise RosterError("Member count mismatch. Run another full scan.")
    players = []
    names = set()
    for row in d["members"]:
        name = row["name"]
        if not re.fullmatch(r"[a-zA-Z0-9]{1,32}", name) or name.casefold() in names:
            raise RosterError("Invalid or duplicate character name. Check the scan.")
        names.add(name.casefold())
        level = row["level"]
        status = row["online"]
        if status is not None and not isinstance(status, bool):
            raise RosterError("Invalid online status.")
        if level is not None and (type(level) != int or not 1 <= level <= 999):
            raise RosterError("Invalid level.")
        seen = (
            timestamp(row["last_seen_online"])
            if row["last_seen_online"] is not None
            else None
        )
        if seen and seen > t + timedelta(seconds=5):
            raise RosterError("A last seen time is later than the scan.")
        players.append(
            Member(name, label(row["class"]), label(row["rank"]), level, status, seen)
        )
    roster = Roster(guild, t, tuple(players))
    if roster.online != d["online_count"]:
        raise RosterError("Online count mismatch. Run another full scan.")
    return roster


def load(path=None):
    try:
        return parse(
            json.loads((path or roster_path()).read_text(encoding="utf-8-sig"))
        )
    except RosterError:
        raise
    except OSError as exc:
        raise RosterError(
            "No readable guild_members.json. Run GuildReader or set ROSTER_PATH."
        ) from exc
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as exc:
        raise RosterError("Invalid roster. Use a complete GuildReader scan.") from exc
