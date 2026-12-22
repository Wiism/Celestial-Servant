# Celestial Servant

GuildReader on Windows writes one complete roster. DiscordBot on Windows or Linux reads it on every command. Each folder has its own launcher and dependencies. You can run the bot while the game is closed.

## Windows setup

1. Stop your old slash command test. Copy the contents of this folder into your existing CelestialServant folder. Keep your local GuildReader/settings.json and GuildReader/output/guild_members.json. Both are intentionally absent here. If starting fresh, the reader creates them. Use Python 3.11 or newer.
2. Keep your existing DISCORD_BOT_TOKEN and DISCORD_TEST_GUILD_ID environment variables. If you set them only in PowerShell, run the launcher from that same window. For double click startup, copy DiscordBot/.env.example to DiscordBot/.env and fill in both values locally. Existing environment variables take priority. Never paste your token into Discord.
3. Run GuildReader/Start.cmd. Open the Guild tab on your primary display. Press F8 and keep the mouse still until the reader confirms the scan. F12 exits the reader. Close the shopping app first because it also listens for F8 and F12. Keep your existing Tesseract installation for fallback recognition.
4. Run DiscordBot/Start.cmd. Try `/ping` and `/guild stats` on the configured server. Leave this console open. Press Ctrl+C to stop the bot. Repeat the scan anytime to update the next lookup.

Both launchers install their own requirements on first use. There is no PowerShell activation step. To check the roster without connecting to Discord, run this from the repository root in PowerShell.

```powershell
.\DiscordBot\Start.cmd --check
```

See [DiscordBot/README.md](DiscordBot/README.md) for all commands, account links, role setup and Linux instructions.

## Keeping data private

The included .gitignore excludes local scans, account links, the token file and settings. Your original Git index already tracks the roster and reader settings. If reusing that repository, run the following from its root to stop tracking future changes while keeping your local files. Review the staged changes before committing. This does not remove prior copies from Git history.

```powershell
git rm --cached --ignore-unmatch GuildReader/output/guild_members.json GuildReader/settings.json
git status
```

If you already have a .gitignore, merge the entries. For two independent Git histories, put each extracted project in a separate repository. Copying these files into an existing repository leaves other tracked folders in place.

## Scope

Last seen records when a scan observed the character online. Logins between scans can be missed. Missing observations are shown separately. The reader keeps prior sightings for returning rows in consecutive scans. A failed scan leaves the previous file in place. The reader does not capture guild chat. This release has no chat relay or automatic game messages.
