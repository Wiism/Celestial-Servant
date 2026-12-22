
import sys
import time
import threading
import dxcam
import cv2
import keyboard

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

from recognition import find_shops, find_shop_window
from automation import ShopScanner
from overlay import ScannerOverlay


SCAN_INTERVAL = 50
CAPTURE_FPS = 60

app = QApplication(sys.argv)

scanner = ShopScanner()
overlay = ScannerOverlay()

screen = app.primaryScreen()
overlay.setGeometry(screen.geometry())
overlay.show()

camera = dxcam.create(output_color="BGR")

toggle_event = threading.Event()
overlay_event = threading.Event()
screenshot_event = threading.Event()
exit_event = threading.Event()

keyboard.add_hotkey("f8", toggle_event.set)
keyboard.add_hotkey("f9", overlay_event.set)
keyboard.add_hotkey("f10", screenshot_event.set)
keyboard.add_hotkey("f12", exit_event.set)

camera.start(target_fps=CAPTURE_FPS)


def scan():

    if exit_event.is_set():
        app.quit()
        return

    if toggle_event.is_set():
        toggle_event.clear()
        scanner.toggle()

    if overlay_event.is_set():
        overlay_event.clear()
        overlay.setVisible(not overlay.isVisible())

    frame = camera.get_latest_frame()

    if frame is None:
        return

    if screenshot_event.is_set():
        screenshot_event.clear()
        cv2.imwrite("screenshot.png", frame)
        print("Screenshot saved")

    start = time.perf_counter()

    window = find_shop_window(frame)
    shops = []

    if window is None:
        shops = find_shops(frame)

    elapsed = (time.perf_counter() - start) * 1000

    if exit_event.is_set():
        app.quit()
        return

    if toggle_event.is_set():
        toggle_event.clear()
        scanner.toggle()

    try:
        scanner.update(frame, shops, window)

    except Exception as error:
        scanner.stop("ERROR")
        print("Scanner error:", error)

    status = [
        f"Scanner: {scanner.state}",
        "SHOP OPEN" if window else "SHOP CLOSED",
        f"Detected: {len(shops)}",
        f"Progress: {scanner.index}/{len(scanner.queue)}",
        f"Captured: {len(scanner.captured_frames)}",
        f"Failed: {len(scanner.failed_shops)}",
        f"Recognition: {elapsed:.1f} ms",
        "F8: Scan | F9: Overlay | F10: Screenshot | F12: Exit"
    ]

    next_shop = None

    if scanner.running and scanner.index < len(scanner.queue):
        next_shop = scanner.queue[scanner.index]

    overlay.update_data(
        shops,
        window,
        status,
        frame.shape,
        next_shop,
        scanner.queue[:scanner.index],
        scanner.failed_shops,
        scanner.running
    )


timer = QTimer()
timer.timeout.connect(scan)
timer.start(SCAN_INTERVAL)

print("MarketScanner ready")
print("F8: Start or stop scanning")
print("F9: Toggle overlay")
print("F10: Screenshot")
print("F12: Exit")

try:
    app.exec()

finally:
    timer.stop()
    scanner.running = False
    keyboard.unhook_all_hotkeys()
    camera.stop()
    camera.release()
    overlay.close()

    print("MarketScanner closed")