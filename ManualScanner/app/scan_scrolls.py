import sys, time, queue, threading, traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QFont
from manual import Reader
from scroll_market import Market
from scroll_reader import engine
from scroll_values import margins, adjust
from scroll_labels import paint_labels

BASE = Path(__file__).resolve().parents[1]


class Overlay(QWidget):
    def __init__(self, screen, size):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
            | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setGeometry(screen.geometry())
        self.scale_x = self.width() / size[0]
        self.scale_y = self.height() / size[1]
        self.labels = []
        self.lines = []

    def paintEvent(self, event):
        paint_labels(self, self.labels)
        if not self.lines:
            return
        p = QPainter(self)
        p.setFont(QFont("Segoe UI", 10))
        width = max(p.fontMetrics().horizontalAdvance(s) for s in self.lines) + 24
        top = self.height() - 94
        p.fillRect(10, top, width, 78, QColor(12, 18, 25, 210))
        for i, line in enumerate(self.lines):
            p.setPen(QColor("#7be4bd" if i == 0 else "#ffffff"))
            p.drawText(22, top + 21 + i * 22, line)
        p.end()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    import dxcam, keyboard, cv2

    engine()
    market = Market(BASE)
    path = BASE / "settings.json"
    limits = margins(path)
    camera = dxcam.create(output_color="BGR")
    reader = Reader(camera.width, camera.height)
    overlay = Overlay(app.primaryScreen(), reader.screen)
    overlay.show()
    actions = queue.SimpleQueue()
    last = {}

    def pressed(key):
        now = time.monotonic()
        if now - last.get(key, 0) > 0.25:
            actions.put(key)
        last[key] = now

    for key in ("f3", "f4", "f7", "f9", "f10", "f12"):
        keyboard.add_hotkey(key, pressed, args=(key,))
    threading.Thread(target=market.run, daemon=True).start()

    def tick():
        save = False
        while not actions.empty():
            k = actions.get()
            if k == "f12":
                app.quit()
                return
            if k == "f9":
                overlay.setVisible(not overlay.isVisible())
            if k == "f7":
                market.manual.set()
            if k == "f10":
                save = True
            if k in ("f3", "f4"):
                adjust(path, limits, k)
        frame = camera.get_latest_frame()
        if frame is None:
            return
        if save:
            cv2.imwrite(str(BASE / "inventory.png"), frame)
        labels = reader.process(frame, market.items, market.settings, limits)
        lines = [
            f"Manual   |   {reader.state}   |   Green above {limits['green_above_percent']}%",
            f"{market.available()} priced   |   {market.status}   |   Last OCR {reader.last_ms:.0f} ms",
            "F3 / F4 Threshold    F7 Reload    F9 Hide    F10 Capture    F12 Exit",
        ]
        if overlay.labels != labels or overlay.lines != lines:
            overlay.labels, overlay.lines = labels, lines
            overlay.update()

    def safe_tick():
        try:
            tick()
        except Exception:
            traceback.print_exc()
            app.exit(1)

    timer = QTimer()
    timer.setTimerType(Qt.PreciseTimer)
    timer.timeout.connect(safe_tick)
    try:
        camera.start(region=reader.rect, target_fps=60, video_mode=True)
        timer.start(16)
        return app.exec()
    finally:
        timer.stop()
        market.stop.set()
        keyboard.unhook_all_hotkeys()
        camera.stop()
        camera.release()
        reader.pool.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    sys.exit(main())
