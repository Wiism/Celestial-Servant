# Celestial Servant

Run the MapleStory guild reader and Discord bot on one computer. Press **F8** with the Guild tab open to update the roster. Discord reads the latest complete scan whenever someone runs a command.

## Linux Mint setup

You need MapleStory working on the Mint desktop, access to the GitHub repository, and the Discord bot token and server ID. The setup script installs the reader and bot dependencies. It does not install MapleStory.

### 1. Check the desktop

Open Terminal on the same computer where you play MapleStory. Run each command block in order.

```bash
echo "$XDG_SESSION_TYPE"
python3 --version
```

The reader needs **x11** and Python **3.10 or newer**. If you see `wayland`, log out, choose an Xorg session at the login screen, then log back in and check again.

### 2. Install and download

```bash
sudo apt update
sudo apt install git python3 python3-venv python3-pip tesseract-ocr tesseract-ocr-eng nano
```

For a fresh installation, run this once.

```bash
cd ~
git clone https://github.com/Wiism/Celestial-Servant.git CelestialServant
cd ~/CelestialServant
bash mint.sh setup
```

If you already cloned the project, open Terminal in that folder, run `git pull --ff-only`, then run `bash mint.sh setup`. Use your actual folder path in place of `~/CelestialServant` below.

### 3. Configure Discord

```bash
nano DiscordBot/.env
```

Replace the two blank values with the bot token and numeric Discord server ID. Leave ROSTER_PATH commented out so both programs use the same local roster.

```dotenv
DISCORD_BOT_TOKEN=PASTE_BOT_TOKEN_HERE
DISCORD_TEST_GUILD_ID=PASTE_SERVER_ID_HERE
```

Press **Ctrl+O**, **Enter**, then **Ctrl+X**. Keep the token private and out of Git.

### 4. Transfer existing guild data

Stop the old Windows bot before copying the database or starting the Mint bot. If this is a new guild installation, skip this step.

Copy these files privately from the old computer into the same paths under `~/CelestialServant`. Setup creates the folders. Copy the previous roster before the first scan to keep last seen history.

1. `DiscordBot/roles.json` holds Discord role IDs. Leave it out to keep role sync disabled.
2. `DiscordBot/data/links.sqlite3` holds verified character links.
3. `GuildReader/output/guild_members.json` holds the roster and last seen times.
4. `GuildReader/settings.json` is optional and holds any custom reader settings.

### 5. Test the Guild tab

Open MapleStory in a window. Open the Guild tab and move Terminal beside it so the entire guild panel stays visible.

```bash
bash mint.sh probe
```

Look for **Guild tab found** and the correct member count. This check leaves the mouse and roster alone. If it fails, make sure the panel is uncovered and try 100% desktop scaling.

### 6. Start both programs

```bash
bash mint.sh start
```

Keep Terminal open. Focus MapleStory, press **F8** once and keep the mouse still until Terminal reports the saved member count. Then try these commands in Discord.

```text
/ping
/guild stats
/guild online
/guild member name:Miism
```

Press **F8** again whenever you want fresh data. **F12** or **Ctrl+C** stops both programs when launched together.

## Next time

Open Terminal and run these two commands.

```bash
cd ~/CelestialServant
bash mint.sh start
```

## Updating from GitHub

Stop the programs first. Setup keeps your existing `.env`.

```bash
cd ~/CelestialServant
git pull --ff-only
bash mint.sh setup
bash mint.sh start
```

## Troubleshooting

1. **mint.sh is missing**. Run `pwd` and `ls`. The folder should contain `mint.sh`, `GuildReader` and `DiscordBot`. Confirm the Mint update has been pushed to your branch.
2. **The guild list jumps too far**. Set `scroll_rate` to 1 and `scroll_wait_ms` to 300 in `GuildReader/settings.json`, then restart the reader.
3. **The bot shows old data**. Run `bash mint.sh check` after a scan to verify the roster file and timestamp. Failed scans keep the previous complete roster. Last seen means a scan observed the character online. Logins between scans can be missed.
4. **Keep Discord running after F12**. Stop the combined launcher first. In separate terminals in the project folder, run `bash mint.sh reader` and `bash mint.sh bot`. F12 then closes only the reader.

## Windows setup

Use Python 3.11 or newer. Copy `DiscordBot/.env.example` to `DiscordBot/.env` and enter the same two settings described above. Existing environment variables take priority.

Run `GuildReader/Start.cmd`, open the Guild tab on the primary display and press **F8**. Run `DiscordBot/Start.cmd` and try `/guild stats`. Each launcher installs its own dependencies. Keep Tesseract with English data installed for fallback recognition. Close MapleAssistant before scanning because it shares the F8 and F12 shortcuts.

See [DiscordBot/README.md](DiscordBot/README.md) for all commands, account links and optional role sync.

## Repository privacy

Keep local scans, character links, settings and credentials out of Git. If the roster and reader settings were already tracked, the repository owner can stop tracking future changes while keeping local copies. Back up local data on other computers before pulling this change.

```bash
git rm --cached --ignore-unmatch GuildReader/output/guild_members.json GuildReader/settings.json
git status
```

Review the staged changes before committing. Earlier versions remain in Git history.
