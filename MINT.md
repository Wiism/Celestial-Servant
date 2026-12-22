# Celestial Servant on Linux Mint

Run the guild reader and Discord bot on the same computer. GuildReader writes GuildReader/output/guild_members.json after a complete scan. DiscordBot reads it on demand. No network share or roster upload is needed. This guide covers the guild reader. MapleStory itself must already work on the desktop.

## Install from GitHub

Open Terminal on the Mint desktop as your normal user. Use Python 3.10 or newer. Check the session type first.

```bash
echo "$XDG_SESSION_TYPE"
python3 --version
```

The reader needs x11. If the result is wayland, log out, select an Xorg session at the login screen and sign back in. DiscordBot can run in either session.

Replace the example repository URL with the URL from the Code button on GitHub.

```bash
sudo apt update
sudo apt install git python3 python3-venv python3-pip tesseract-ocr tesseract-ocr-eng
git clone https://github.com/YOURUSERNAME/CelestialServant.git CelestialServant
cd CelestialServant
bash mint.sh setup
nano DiscordBot/.env
```

If you already have a clone, enter its directory and run `git pull --ff-only` instead of cloning again. Run setup and edit the file as above. Setup uses separate virtual environments, preserves the existing .env and can be run again after updates.

Set DISCORD_BOT_TOKEN and DISCORD_TEST_GUILD_ID in .env. The ID is the numeric Discord server ID. Leave ROSTER_PATH commented so the bot reads the local reader output. Save with Ctrl+O, Enter and Ctrl+X. Existing shell variables take priority over .env.

## Move the working bot

Stop the old Windows bot before copying its database or starting the Mint bot. Transfer the following files privately if you want to preserve existing data. Use the same relative paths on Mint. Setup creates the directories.

* DiscordBot/roles.json enables your configured cosmetic roles.
* DiscordBot/data/links.sqlite3 keeps Discord account links.
* GuildReader/output/guild_members.json retains last seen observations. Copy before your first scan.
* GuildReader/settings.json retains custom OCR corrections and scroll settings if needed.

Keep .env and these local files out of Git. Restarting with role sync configured and a recent scan can update linked accounts. For a trial without role writes, leave roles.json out until ready.

## First scan

1. Start MapleStory in a window. Keep the entire Guild tab visible, including the column headings, member count and scrollbar. Keep the terminal beside it.
2. Run `bash mint.sh probe`. This captures the screen and reports the detected member count without moving the pointer or writing a roster. If the tab is covered, move the terminal. If detection fails, try 100% desktop scaling and a game window matching the original reader's interface scale.
3. Run `bash mint.sh start` and focus the game. Press F8 and keep your mouse still until the terminal reports a saved scan. Repeat F8 whenever you want fresh data. Scans are manual. A failed scan leaves the previous file intact.
4. Try `/guild stats`, `/guild online` or `/guild member` in Discord. The bot reads the latest complete scan, and the response includes the scan time.
5. With the combined launcher, F12, Ctrl+C or either program exiting stops both. Keep the terminal open during use.

## Troubleshooting

Run `bash mint.sh reader` and `bash mint.sh bot` in separate terminals if you want Discord to stay online when the reader exits. F12 then stops only the reader. Stop the combined launcher first. Run `bash mint.sh check` after a scan to validate the JSON and commands offline. No bot token is needed for probe, reader or check.

If the probe works but F8 cannot scroll, focus the game and use windowed mode. Check whether Mint or the game captures the function keys. If the list jumps too far, set scroll_rate to 1 and scroll_wait_ms to 300 in GuildReader/settings.json. Restart the reader after changing settings. A game client that ignores X11 wheel events may need further compatibility work.

If mint.sh is missing, check the branch and confirm the Mint update was pushed to GitHub. If Python is older than 3.10, use a Mint installation with a newer Python before setup. Avoid running the bot with sudo.

## Updates

Stop the launcher, then run these commands in the repository.

```bash
git pull --ff-only
bash mint.sh setup
bash mint.sh start
```
