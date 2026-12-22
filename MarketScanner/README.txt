MarketScanner   |   Scroll alerts

Extract the contents into the existing MarketScanner folder, beside automation.py,
overlay.py, recognition.py, target.png and leave_store.png. Keep your existing
Python environment. This adds a separate launcher and leaves main.py intact.
Use the latest versions from this conversation, including the overlay with
colored progress boxes and the scanner with mouse parking.

Install Tesseract OCR for Windows with English data. If needed, run in PowerShell

    winget install --id UB-Mannheim.TesseractOCR -e

The program checks PATH and the standard installation directories. Set the
TESSERACT_EXE environment variable to the full executable path for other locations.

From MarketScanner in PowerShell

    .\.venv\Scripts\python.exe check_scrolls.py
    .\.venv\Scripts\python.exe scan_scrolls.py

The first command is an offline check with the provided screenshot and historical
Zenith data. Supply a screenshot path to check your own image against the local
live cache. The scanner uses local English OCR. Only market ID requests leave
the program. F10 deliberately saves a local full screen image.

Use the same primary monitor and game layout as before. Run one scanner at a time.
Wait for the priced count to rise. F8 starts a pass through visible shops or
stops a normal pass. When DEAL appears, the scanner beeps and leaves the shop
open. The gold marker gives the smaller of the two discounts. Check the name,
grade, quantity and price in game, close the shop yourself, then press F8 to
advance to the next shop. There is no automatic buying. F9 toggles the overlay.
F12 quits. F7 imports a new export and requests a refresh. No OCR or click
test on Windows has been performed by the developer of this package.

In scroll_settings.json, minimum_discount_percent defaults to 25. Both
benchmarks must meet that threshold. Each uses the ten most recent valid sales,
sorted by transaction time. Sale prices are not weighted by quantity.
Discount = 100 times (reference less asking price) divided by reference.
This measures the listed discount before taxes. It does not predict resale profit.

Only visible rows are checked. No scrolling or hovering. Gray rows are ignored.
Two OCR passes must agree on the price. Skipped reads and matches are printed
in the terminal. For listings with more than one item, default single mode skips
the listing. Set unit_price_mode to bundle if the displayed amount is a total
or each if it is already a unit price. Restart after changing settings.
The gold icon check uses the Earring Greater icon in sample.png. This is a
heuristic. Set infer_gold_greater to false to skip grade guesses. Other clipped
names require a visible grade prefix and one matching record. Unknown names,
missing histories and ambiguous matches are skipped.

scroll_catalog.json maps permanent Basil IDs to names. Null means only the ID
was available. scroll_seed_Zenith.json contains only ten recent prices or fewer
per item and original fetch times from the December 15 export. No seller records
are bundled. First launch refreshes expired records. Prices are cached by world
in scroll_prices_Zenith.json. Updates are requested about hourly while running,
spaced by at least one second. The maximum cache age is two hours by default.
A partial refresh only covers items marked priced. The scanner does not start
with zero usable prices. A 403 response or rate limit pauses live requests.

If live downloads fail, open Investment Finder v14 on meso.watch, select
Collector Settings, choose Scrolls in Zenith and refresh outdated items with
the collector enabled. Wait until it finishes. Choose Export market cache.
Copy the new meso-market-cache.json into the MarketScanner folder, replacing
any earlier export. Press F7. The local import works even during a server
cooldown. Retain the original export filename. A new export with old sale
fetch times still counts as old data.

To import more names, save a copy of the scroll table HTML as scroll_rows.txt
in the scanner folder and press F7. Full names come from the title attribute.
The table's displayed prices are not treated as ten sale histories.

Optional checks
    .\.venv\Scripts\python.exe test_scrolls.py
