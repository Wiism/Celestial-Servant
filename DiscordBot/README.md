# DiscordBot

Run one process for the bot. The original slash_test.py now launches the same bot. The standalone send_test.py stays available for manual use and is never started by the bot. No channel ID or message reading permission is needed for roster queries. Server registration updates only the names guild, ping and snail for your configured application and test server.

## Commands

Replies are private to whoever runs the command. Everyone on the configured server with access to the commands can request roster information. Use Discord's integration settings to restrict access if the server includes guests. Each reply shows its scan time. After 30 minutes a warning appears. Page controls last three minutes. Run the command again for a fresh result.

* `/guild online` lists characters observed online.
* `/guild roster` shows ten people per page with status, name, level, class and rank. Optional filters are class, rank, level_min and level_max. Sort by name, level, class, rank or seen. Try `/guild roster class:Bandit sort:level`.
* `/guild member name:Miism` shows a profile with the last online observation. Type a few letters to see name suggestions.
* `/guild inactive days:7` shows offline members last seen at least seven days before the scan, oldest first. The default is seven. An old scan cannot by itself make a character inactive.
* `/guild unseen` lists members who have never been observed online in the retained data.
* `/guild stats` shows class counts, ranks, levels and online totals.
* `/guild me` shows your linked character.
* `/ping` and `/snail` keep the original test commands.

## Account links

The next three commands require Manage Server. Verify the person and character in game first. A Discord nickname is insufficient to establish ownership.

1. Use `/guild link` and select the Discord member and character. Each account has one character and each character has one account. The mapping survives restarts in data/links.sqlite3.
2. The member can now use `/guild me`. Roles are optional.
3. Use `/guild unlink` to remove a link and currently configured cosmetic roles. To change characters, unlink before linking again. Only current Discord members are selectable.
4. Use `/guild sync` to apply configured roles immediately or retry skipped updates.

## Optional automatic roles

Leave roles.json absent to disable all role writes. The bot never creates roles. Exact levels already appear in profiles.

1. Create dedicated cosmetic roles without permissions, channel grants or access to private resources. Put them below the bot's role and give the bot Manage Roles only if you enable this feature.
2. Open roles.example.json. Replace only the desired null values with the matching Discord role IDs in quotes. Use each ID once. Keep unused entries null. Save the completed copy as roles.json beside bot.py.
3. For example, assign separate roles to Bandit, Mesonaut, and level thresholds 30, 50, 70 and 90. A level 57 Bandit with the Mesonaut rank receives Bandit, Mesonaut and the 50 tier if all are mapped. For no level roles leave those IDs null.
4. Run a fresh scan and use `/guild sync`. Check the result on your test server. The bot also checks every minute for a changed scan, link or mapping. Starting the bot with a valid mapping and recent roster also triggers an update.

A scan older than 30 minutes cannot change roles through sync. A missing character is skipped, so review departures manually. Configured roles are dedicated to this bot. Sync can remove any configured role that no longer applies to a linked account. Unmapped roles stay untouched. Removing a role ID from the file stops managing it and leaves any existing assignments in place. Individual failures can leave a partial update. Check the console and retry with /guild sync.

## Linux

Only the DiscordBot folder is required. Use Python 3.11 or newer. Copy your private environment file or set the two environment variables from .env.example. Stop the Windows bot before switching. Copy data/links.sqlite3 while stopped if you want to retain account links. Copy roles.json only if enabling roles on this host.

From the DiscordBot folder, create the environment and local data directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
mkdir -p data
```

Copy the Windows reader's latest guild_members.json into data/ or set ROSTER_PATH to a private synced file. If GuildReader is beside DiscordBot, the default is GuildReader/output/guild_members.json. Relative overrides resolve from DiscordBot. For example, set ROSTER_PATH=data/guild_members.json to force the local copy. Arrange file transfer separately for ongoing updates. Replace the file atomically after each transfer. Keep the same Windows reader output between scans so last seen history carries over.

```sh
.venv/bin/python bot.py --check
.venv/bin/python bot.py
```

The check validates the file and builds the commands offline. It does not check your token, server permissions or connectivity. The bot can start before the first scan. Roster queries report a missing file until one is available.
