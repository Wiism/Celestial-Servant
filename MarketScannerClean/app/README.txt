MarketScanner testing copy

Place MarketScannerClean next to your original MarketScanner folder and open Start.cmd. It uses the existing .venv and Tesseract installation. Keep the original environment in place. To run separately with an activated Python environment, use python -B app/scan_scrolls.py from MarketScannerClean. The required Python packages are in app/requirements.txt. English Tesseract OCR must also be installed.

Start in manual mode. Open and scroll shops yourself. You should see price labels only. An asterisk means the gold icon was used to estimate the grade. Gray means the comparison is unreliable or unavailable. Red means above market. Yellow means at market through the green cutoff. Green means strictly more than the cutoff below market.

F3 lowers the cutoff. F4 raises it. Changes save to settings.json.
F7 reloads scroll_snapshot.json. Prices expire two hours after export. An optional local meso-market-cache.json can supply recent ten sale histories.
F8 starts or stops automatic clicking. Automatic mode pauses on green. After a deal close the shop yourself, then press F8 to continue.
F9 toggles the overlay. F10 saves screenshot.png locally. F12 exits.

Check the labels and template positions in manual mode first. The scanner assumes that the game is on the primary monitor and visible during automation.
