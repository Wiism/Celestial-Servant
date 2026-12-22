
import sys
import time
import dxcam
import keyboard

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from overlay import ScannerOverlay
from recognition import find_shops, find_shop_window

app = QApplication(sys.argv)

overlay = ScannerOverlay()

screen = app.primaryScreen()
overlay.setGeometry(screen.geometry())

camera = dxcam.create(output_color="BGR")

overlay.show()


def scan():

    if keyboard.is_pressed("f12"):
        app.quit()
        return

    frame = camera.grab()

    if frame is None:
        return

    start = time.perf_counter()

    window = find_shop_window(frame)
    shops = []

    if not window:
        shops = find_shops(frame)

    elapsed = (time.perf_counter() - start) * 1000

    state = "SHOP OPEN" if window else "SHOP CLOSED"

    status = (
        f"{state} | "
        f"Shops: {len(shops)} | "
        f"{elapsed:.0f} ms"
    )

    overlay.update_data(
        shops,
        window,
        status,
        frame.shape
    )


timer = QTimer()
timer.timeout.connect(scan)
timer.start(100)

try:
    app.exec()
finally:
    timer.stop()
    camera.release()
