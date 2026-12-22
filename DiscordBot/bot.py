"""Celestial Servant. Run with --check to validate locally without connecting."""

import argparse
import logging
import os
import sqlite3
from typing import Literal

import discord
from discord import app_commands as ac
from discord.ext import tasks
from dotenv import load_dotenv
from guild_data import ROOT, RosterError, load, roster_path
from links import Links, RoleSync, read_mapping
from panels import listing, profile, show, stats


async def choices(interaction, current):
    try:
        r = load()
        field = {"name": "name", "job": "job", "class": "job", "rank": "rank"}[
            next(
                opt["name"]
                for sub in interaction.data["options"]
                for opt in sub["options"]
                if opt.get("focused")
            )
        ]
        values = {getattr(m, field) for m in r.members}
        query = current.strip().casefold()
        hits = sorted(
            (v for v in values if query in v.casefold()),
            key=lambda v: (not v.casefold().startswith(query), v.casefold()),
        )
        return [ac.Choice(name=v, value=v) for v in hits[:25]]
    except (RosterError, KeyError, StopIteration):
        return []


def find(r, name):
    member = r.get(name)
    if not member:
        raise RosterError(
            "No match in this scan. Pick a character from the name suggestions."
        )
    return member


class Guild(
    ac.Group, name="guild", description="Celestial guild roster and character links"
):
    def __init__(self, sync):
        super().__init__()
        self.roles = sync

    @ac.command(description="See who was online in the most recent complete scan.")
    async def online(self, i: discord.Interaction):
        await show(i, listing(load(), "online"))

    @ac.command(description="Browse every member or filter by class, rank and level.")
    @ac.rename(job="class")
    @ac.autocomplete(job=choices, rank=choices)
    @ac.describe(
        job="MapleStory class",
        rank="Guild rank",
        level_min="Lowest level",
        level_max="Highest level",
        sort="Level and last seen show the highest or latest first.",
    )
    async def roster(
        self,
        i: discord.Interaction,
        job: str | None = None,
        rank: str | None = None,
        level_min: ac.Range[int, 1, 999] = 1,
        level_max: ac.Range[int, 1, 999] = 999,
        sort: Literal["name", "level", "rank", "class", "seen"] = "name",
    ):
        await show(
            i,
            listing(
                load(),
                "roster",
                job=job,
                rank=rank,
                level_min=level_min,
                level_max=level_max,
                sort=sort,
            ),
        )

    @ac.command(
        description="Look up a character's class, level, rank, status and last sighting."
    )
    @ac.autocomplete(name=choices)
    async def member(self, i: discord.Interaction, name: str):
        r = load()
        await show(i, [profile(r, find(r, name))])

    @ac.command(
        description="Show offline characters last seen at least this many days before the scan."
    )
    async def inactive(self, i: discord.Interaction, days: ac.Range[int, 1, 3650] = 7):
        await show(i, listing(load(), "inactive", days=days))

    @ac.command(description="See members who have never been observed online.")
    async def unseen(self, i: discord.Interaction):
        await show(i, listing(load(), "unseen"))

    @ac.command(
        description="See counts by class and rank, level range and online totals."
    )
    async def stats(self, i: discord.Interaction):
        await show(i, [stats(load())])

    @ac.command(description="See the character linked to your Discord account.")
    async def me(self, i: discord.Interaction):
        name = self.roles.links.all().get(i.user.id)
        if not name:
            raise RosterError(
                "Ask a server manager to verify your character and use /guild link."
            )
        r = load()
        await show(i, [profile(r, find(r, name))])

    @ac.command(
        description="Server managers only. Link a verified Discord member and character."
    )
    @ac.checks.has_permissions(manage_guild=True)
    @ac.autocomplete(name=choices)
    @ac.describe(
        user="Verified Discord member", name="Character in the latest guild scan"
    )
    async def link(self, i: discord.Interaction, user: discord.Member, name: str):
        if user.bot:
            raise RosterError("Pick a human member.")
        m = find(load(), name)
        self.roles.links.add(user.id, m.name)
        await i.response.send_message(
            f"Linked <@{user.id}> to **{m.name}**. They can now use /guild me.",
            ephemeral=True,
        )

    @ac.command(
        description="Server managers only. Remove a link and any configured cosmetic roles."
    )
    @ac.checks.has_permissions(manage_guild=True)
    async def unlink(self, i: discord.Interaction, user: discord.Member):
        await i.response.defer(ephemeral=True)
        await self.roles.unlink(i.guild, user, read_mapping())
        await i.followup.send("Removed the link.", ephemeral=True)

    @ac.command(
        description="Server managers only. Apply configured cosmetic roles from a fresh scan."
    )
    @ac.checks.has_permissions(manage_guild=True)
    async def sync(self, i: discord.Interaction):
        await i.response.defer(ephemeral=True)
        message = await self.roles.run(i.guild, load(), read_mapping(), force=True)
        await i.followup.send(message, ephemeral=True)


class Bot(discord.Client):
    def __init__(self, server_id):
        super().__init__(
            intents=discord.Intents(guilds=True),
            allowed_mentions=discord.AllowedMentions.none(),
        )
        self.server = discord.Object(id=server_id)
        self.tree = ac.CommandTree(self)
        self.roles = RoleSync(
            Links(server_id, os.getenv("MAPLE_GUILD", "Celestial").strip())
        )
        self.tree.add_command(Guild(self.roles), guild=self.server)
        self.tree.error(self.command_error)
        self.last_error = None

        @self.tree.command(
            name="ping",
            description="Check that the bot is responding.",
            guild=self.server,
        )
        async def ping(i: discord.Interaction):
            await i.response.send_message("Pong! The bot is online.", ephemeral=True)

        @self.tree.command(name="snail", description="It's a snail.", guild=self.server)
        async def snail(i: discord.Interaction):
            await i.response.send_message(
                "https://klipy.com/gifs/maplestory-snail-by-meloni", ephemeral=True
            )

    def payloads(self):
        for command in self.tree.get_commands(guild=self.server):
            data = command.to_dict(self.tree)
            for key in ("contexts", "integration_types", "dm_permission"):
                data.pop(key, None)
            yield data

    async def setup_hook(self):
        # Register just these names so other commands on this app survive.
        for data in self.payloads():
            await self.http.upsert_guild_command(
                self.application_id, self.server.id, data
            )
        self.watch.start()

    async def on_ready(self):
        print(f"Logged in as {self.user}. Try /guild stats or /ping.")

    async def close(self):
        self.watch.cancel()
        await super().close()

    @tasks.loop(seconds=60)
    async def watch(self):
        if not self.is_ready():
            return
        try:
            mapping = read_mapping()
            if not mapping:
                self.roles.processed = None
                return
            r = load()
            if r.ages() > 1800:
                return
            result = await self.roles.run(self.get_guild(self.server.id), r, mapping)
            if result:
                print(result)
            self.last_error = None
        except (RosterError, sqlite3.Error, OSError, discord.HTTPException) as exc:
            if str(exc) != self.last_error:
                logging.getLogger(__name__).warning("Role sync skipped. %s", exc)
                self.last_error = str(exc)

    async def command_error(self, i, error):
        exc = getattr(error, "original", error)
        if isinstance(exc, ac.MissingPermissions):
            message = "This command requires Manage Server."
        elif isinstance(exc, RosterError):
            message = str(exc)
        else:
            logging.getLogger(__name__).error("Guild command failed", exc_info=exc)
            message = "Command failed. Check the bot console for details."
        send = i.followup.send if i.response.is_done() else i.response.send_message
        await send(message, ephemeral=True)


def main():
    load_dotenv(ROOT / ".env", encoding="utf-8-sig")
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check commands and roster without logging in",
    )
    args = parser.parse_args()
    if args.check:
        print("Roster file", roster_path())
        try:
            r = load()
            print(
                f"{r.name} | {r.online}/{len(r.members)} online | {len(r.select('unseen'))} unseen | {r.scanned.isoformat()}"
            )
            print("Mapped roles", len(read_mapping()))
            for data in Bot(1).payloads():
                print(
                    "/" + data["name"],
                    " ".join(sub["name"] for sub in data.get("options", [])),
                )
        except RosterError as exc:
            raise SystemExit(str(exc))
        return
    token = os.getenv("DISCORD_BOT_TOKEN", "").strip()
    server = os.getenv("DISCORD_TEST_GUILD_ID", "").strip()
    if not token or not server.isdecimal() or not 0 < int(server) < 2**64:
        raise SystemExit(
            "Set DISCORD_BOT_TOKEN and DISCORD_TEST_GUILD_ID in the environment or copy .env.example to .env and fill it in."
        )
    print("Roster file", roster_path())
    Bot(int(server)).run(token)


if __name__ == "__main__":
    main()
