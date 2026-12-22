MapleAssistant

Setup
Extract MapleAssistant beside the original MarketScanner folder so Start.cmd can reuse its .venv. Keep your existing Tesseract installation with English data. For a fresh Python environment, install the packages in app/requirements.txt.

Copy your current scroll_snapshot.json into the same folder as Start.cmd for Market prices. You can also copy settings.json from ManualScanner before launching. Missing key bindings are added on startup. Each shortcut must be unique. Restart after changing settings.

Use the game on the primary monitor with the same layout as the screenshots. Run Start.cmd once. The assistant reads screen regions locally and never clicks. It starts in Market mode.

Shared controls
F1    Switch between Market and Training. Leaving Training pauses the session.
F9    Show or hide the overlay. Tracking continues while hidden.
F10   Save the active capture region as inventory.png or xp_counter.png.
F12   Save the current session and exit.

Training
F2    Start when the displayed XP matches your game. Press again to pause or resume.
F5    Finish and save this session. Press F2 to start a fresh one.
F6    While running, open inventory in the same position as the example you sent and press F6. Check the displayed balance. Repeat at least 10 seconds later to measure the change. Record a new starting balance after resuming.

The reader checks the EXP counter ten times a second. Net XP includes party bonuses and losses reflected in that counter. Repeated readings add nothing. Leave the counter visible while tracking. Pause before switching characters or leaving the game. If the counter stays unreadable, press F10 in Training and check xp_counter.png.

Rates appear after 10 active seconds. Recent uses up to five active minutes. The level time estimate uses the recent rate and displayed percentage. If a level change is detected, XP gained up to the rollover between samples can be missing. The overlay flags that total as a lower bound.

Meso income is the net balance change between recorded checks, including purchases and sales. The hourly rate uses only time between those checks. This version does not track individual pickups or chat.

Session summaries are saved in sessions.sqlite3 beside Start.cmd every ten seconds during tracking, on pause, on reset and on exit. Opening the program starts a fresh session.

Market
Open centered shops and scroll normally. F3 and F4 adjust the green discount threshold. F7 reloads the latest local Zenith export. Prices expire after two hours. Gray labels mean a reliable comparison is unavailable. An asterisk means the icon supplied the grade.
