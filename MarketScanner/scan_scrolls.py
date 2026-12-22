import sys, os, time, threading, queue, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QFont

BASE = Path(__file__).resolve().parent
os.chdir(BASE)
app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
import dxcam, cv2, keyboard
from recognition import find_shop_window, find_shops
from overlay import ScannerOverlay
from scroll_reader import engine
from scroll_market import Market


class DealOverlay(ScannerOverlay):
    deals = []

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.deals:
            return
        p = QPainter(self)
        p.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        for (x, y, w, h), _, pct in self.deals:
            left, top = int(x * self.scale_x), int(y * self.scale_y)
            width, height = int(w * self.scale_x), int(h * self.scale_y)
            p.setPen(QPen(QColor("#ffce34"), 3))
            p.drawRect(left - 3, top - 3, width + 6, height + 6)
            label = f"{pct:.1f}% OFF"
            size = p.fontMetrics().horizontalAdvance(label) + 18
            pos = left + width + 12
            if pos + size > self.width():
                pos = left - size - 12
            p.fillRect(pos, top, size, 27, QColor("#ffce34"))
            p.setPen(QColor("#181811"))
            p.drawText(pos + 9, top + 19, label)
        p.end()


from scroll_cycle import ScrollCycle

engine()
market = Market(BASE)
pool = ThreadPoolExecutor(max_workers=1)
scanner = ScrollCycle(market, pool, app.beep)
overlay = DealOverlay()
overlay.setGeometry(app.primaryScreen().geometry())
overlay.show()
cam = dxcam.create(output_color="BGR")
events = queue.SimpleQueue()
quit_now = threading.Event()
last = {}


def pressed(key):
    now = time.monotonic()
    if now - last.get(key, 0) > 0.4:
        events.put(key)
    last[key] = now


for key in ("f7", "f8", "f9", "f10"):
    keyboard.add_hotkey(key, pressed, args=(key,))
keyboard.add_hotkey("f12", quit_now.set)
threading.Thread(target=market.run, daemon=True).start()
cam.start(target_fps=30, video_mode=True)


def scan():
    if quit_now.is_set():
        app.quit()
        return
    frame = cam.get_latest_frame()
    if frame is None:
        return
    start = time.perf_counter()
    window = find_shop_window(frame)
    shops = [] if window else find_shops(frame)
    ms = (time.perf_counter() - start) * 1000
    while not events.empty():
        action = events.get()
        if action == "f7":
            market.manual.set()
        elif action == "f8":
            scanner.control(window)
        elif action == "f9":
            overlay.setVisible(not overlay.isVisible())
        elif action == "f10":
            cv2.imwrite("screenshot.png", frame)
    if quit_now.is_set():
        app.quit()
        return
    was = scanner.state
    scanner.tick(frame, shops, window)
    if was != "DEAL" and scanner.state == "DEAL":
        overlay.show()
    overlay.deals = scanner.alerts if window else []
    active = (
        scanner.queue[scanner.index]
        if scanner.running and scanner.index < len(scanner.queue)
        else None
    )
    status = [
        f"{scanner.state}  |  {scanner.index}/{len(scanner.queue)}  |  {ms:.0f} ms  |  {len(shops)} shops",
        f"{market.world}  |  {market.available()}/{len(market.items)} priced  |  {market.status}",
        f"{scanner.notice}  |  Failed {len(scanner.failed_shops)}",
        "F7 Refresh   F8 Scan / Resume   F9 Overlay   F10 Screenshot   F12 Exit",
    ] + [d[1] for d in scanner.alerts]
    overlay.update_data(
        shops,
        window,
        status,
        frame.shape,
        active,
        scanner.queue[: scanner.index],
        scanner.failed_shops,
        scanner.running,
    )


def safe_tick():
    try:
        scan()
    except Exception:
        traceback.print_exc()
        scanner.stop("ERROR")
        app.quit()


timer = QTimer()
timer.timeout.connect(safe_tick)
timer.start(50)
try:
    app.exec()
finally:
    market.stop.set()
    keyboard.unhook_all_hotkeys()
    cam.stop()
    cam.release()
    pool.shutdown(wait=False, cancel_futures=True)
