"""Officer verified links and optional dedicated cosmetic roles."""

import asyncio
import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

import discord
from guild_data import ROOT, RosterError


class Links:
    def __init__(self, server, guild, folder=ROOT / "data"):
        self.file = Path(folder) / "links.sqlite3"
        self.key = (str(server), guild.casefold())

    def query(self, sql, *values):
        self.file.parent.mkdir(exist_ok=True, parents=True)
        with closing(sqlite3.connect(self.file, timeout=1)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS links (
                server TEXT, guild TEXT, user TEXT, character TEXT COLLATE NOCASE,
                PRIMARY KEY(server,guild,user), UNIQUE(server,guild,character))""")
            return db.execute(sql, (*self.key, *values)).fetchall()

    def all(self):
        return {
            int(uid): name
            for uid, name in self.query(
                "SELECT user,character FROM links WHERE server=? AND guild=?"
            )
        }

    def add(self, uid, name):
        try:
            self.query("INSERT INTO links VALUES (?,?,?,?)", str(uid), name)
        except sqlite3.IntegrityError:
            raise RosterError(
                "That account or character already has a link. Check it before unlinking."
            )

    def delete(self, uid):
        self.query("DELETE FROM links WHERE server=? AND guild=? AND user=?", str(uid))


def read_mapping(path=ROOT / "roles.json"):
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or set(data) - {"class", "rank", "level"}:
            raise ValueError
        result = {}
        for kind, rows in data.items():
            if not isinstance(rows, dict):
                raise TypeError
            for label, role_id in rows.items():
                if role_id is None:
                    continue
                if (
                    not str(role_id).isdecimal()
                    or not 0 < int(role_id) < 2**64
                    or int(role_id) in result
                ):
                    raise ValueError
                if kind == "level":
                    if not label.isdecimal() or not 1 <= int(label) <= 999:
                        raise ValueError
                    label = int(label)
                else:
                    label = label.strip().casefold()
                if not label or (kind, label) in result.values():
                    raise ValueError
                result[int(role_id)] = (kind, label)
        return result
    except (OSError, ValueError, TypeError) as exc:
        raise RosterError(
            "Check roles.json. Each configured role needs its own numeric ID."
        ) from exc


def desired(mapping, player):
    fields = {
        "class": player.job.casefold(),
        "rank": player.rank.casefold(),
        "level": player.level,
    }
    for kind, value in fields.items():
        if value in (None, "unknown", "?") and any(
            k == kind for k, _ in mapping.values()
        ):
            raise RosterError("Incomplete character data. Skipped role changes.")
    fields["level"] = max(
        (n for k, n in mapping.values() if k == "level" and n <= (player.level or 0)),
        default=None,
    )
    return {rid for rid, (kind, label) in mapping.items() if fields[kind] == label}


def validated_roles(server, mapping):
    if not server or not server.me or not server.me.guild_permissions.manage_roles:
        raise RosterError("Role sync needs Manage Roles on the bot.")
    roles = {}
    for rid in mapping:
        role = server.get_role(rid)
        if (
            not role
            or not role.is_assignable()
            or role.permissions.value
            or any(ch.overwrites_for(role).pair()[0].value for ch in server.channels)
        ):
            raise RosterError(
                f"Check role {rid}. Use a dedicated cosmetic role with no permissions or channel grants below the bot."
            )
        roles[rid] = role
    return roles


async def apply(member, roles, wanted):
    current = {role.id for role in member.roles if role.id in roles}
    if current - wanted:
        await member.remove_roles(
            *(roles[r] for r in current - wanted), reason="Celestial character update"
        )
    if wanted - current:
        await member.add_roles(
            *(roles[r] for r in wanted - current), reason="Celestial character update"
        )
    return current != wanted


class RoleSync:
    def __init__(self, links):
        self.links = links
        self.lock = asyncio.Lock()
        self.processed = None

    async def run(self, server, roster, mapping, force=False):
        async with self.lock:
            if not mapping:
                return "Role sync is off. Configure roles.json to enable it."
            pairs = self.links.all()
            state = (roster.scanned, mapping, pairs)
            if not force and self.processed == state:
                return
            if roster.ages() > 1800:
                raise RosterError(
                    "Scan again before syncing roles. The roster is over 30 minutes old."
                )
            roles = validated_roles(server, mapping)
            changed = checked = skipped = 0
            for uid, name in pairs.items():
                player = roster.get(name)
                if not player:
                    skipped += 1
                    continue
                try:
                    wanted = desired(mapping, player)
                    member = await server.fetch_member(uid)
                    changed += int(await apply(member, roles, wanted))
                    checked += 1
                except (discord.HTTPException, RosterError) as exc:
                    skipped += 1
                    logging.getLogger(__name__).warning(
                        "Role update skipped for %s (%s)", name, exc
                    )
            self.processed = state
            return f"Checked {checked} linked accounts. Changed {changed}. Skipped {skipped}."

    async def unlink(self, server, user, mapping):
        async with self.lock:
            if user.id not in self.links.all():
                raise RosterError("That account has no link.")
            if mapping:
                roles = validated_roles(server, mapping)
                member = await server.fetch_member(user.id)
                await apply(member, roles, set())
            self.links.delete(user.id)
