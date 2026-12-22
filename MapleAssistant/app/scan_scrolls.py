import sys, time, queue, threading, traceback
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QFont
from manual import Reader
from training import Session, panel
import xp_reader, balance
from scroll_market import Market
from scroll_reader import engine
from scroll_values import adjust
from controls import configure, hint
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
        height = len(self.lines) * 22 + 12
        top = self.height() - height - 12
        p.fillRect(10, top, width, height, QColor(12, 18, 25, 210))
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
    limits = configure(path, keyboard)
    help_line = hint(limits["hotkeys"])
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

    for action, key in limits["hotkeys"].items():
        keyboard.add_hotkey(key, pressed, args=(action,))
    threading.Thread(target=market.run, daemon=True).start()

    training = False
    session = Session(BASE / "sessions.sqlite3")
    reading = None
    balance_job = None
    notice = ""
    notice_until = 0
    screen = app.primaryScreen()

    def tick():
        nonlocal training, reading, balance_job, notice, notice_until
        save = False
        while not actions.empty():
            k = actions.get()
            if k == "exit":
                app.quit()
                return
            if k == "mode":
                session.pause(time.monotonic())
                training = not training
                reading = None
                notice = ""
                overlay.lines = []
                overlay.labels = []
                overlay.update()
                camera.stop()
                camera.start(
                    region=(
                        xp_reader.region(*reader.screen) if training else reader.rect
                    ),
                    target_fps=10 if training else 60,
                    video_mode=True,
                )
                timer.setInterval(100 if training else 16)
                continue
            if k == "toggle_overlay":
                overlay.setVisible(not overlay.isVisible())
            if training:
                now = time.monotonic()
                if k == "session":
                    if session.start is not None:
                        session.pause(now)
                    elif reading is not None:
                        session.begin(now, reading)
                    else:
                        notice = "Wait for a readable XP counter"
                        notice_until = now + 2
                elif k == "reset":
                    session.finish(now)
                    notice = "Reset complete"
                    notice_until = now + 2
                elif k == "balance" and balance_job is None:
                    if session.start is None:
                        notice = "Start training before recording a balance"
                        notice_until = now + 2
                    else:
                        balance_job = (
                            session,
                            session.segment,
                            now,
                            reader.pool.submit(balance.decode, balance.crop(screen)),
                        )
                        session.message = "Reading inventory..."
                elif k == "save_capture":
                    save = True
                continue
            if k == "reload_prices":
                market.manual.set()
            if k == "save_capture":
                save = True
            if k in ("lower_threshold", "raise_threshold"):
                adjust(path, limits, k)
        frame = camera.get_latest_frame()
        if frame is None:
            return
        if balance_job and balance_job[3].done():
            _, segment, at, job = balance_job
            balance_job = None
            if session.start is not None and segment == session.segment:
                try:
                    result = job.result()
                except Exception as error:
                    print(error)
                    result = None
                session.record_balance(result, at)
        if training:
            now = time.monotonic()
            if save:
                cv2.imwrite(str(BASE / "xp_counter.png"), frame)
            reading = xp_reader.read_xp(frame)
            session.observe(now, reading)
            lines = panel(
                session,
                reading,
                now,
                limits["hotkeys"],
                notice if now < notice_until else "",
            )
            if overlay.lines != lines:
                overlay.lines = lines
                overlay.labels = []
                overlay.update()
            return
        if save:
            cv2.imwrite(str(BASE / "inventory.png"), frame)
        labels = reader.process(frame, market.items, market.settings, limits)
        lines = [
            f"Manual   |   {reader.state}   |   Green above {limits['green_above_percent']}%",
            f"{market.available()} priced   |   {market.status}   |   Last OCR {reader.last_ms:.0f} ms",
            help_line,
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
        session.close(time.monotonic())
        market.stop.set()
        keyboard.unhook_all_hotkeys()
        camera.stop()
        camera.release()
        reader.pool.shutdown(wait=False, cancel_futures=True)


if __name__ == "__main__":
    sys.exit(main())
