
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor, QPen, QFont


BOX_PADDING = 5
BOX_THICKNESS = 2

GREEN = QColor(0, 255, 0)
YELLOW = QColor(255, 220, 0)
BLUE = QColor(0, 150, 255)
GRAY = QColor(150, 150, 150)
RED = QColor(255, 60, 60)
WHITE = QColor(255, 255, 255)


class ScannerOverlay(QWidget):

    def __init__(self):
        super().__init__()

        self.shops = []
        self.shop_window = None

        self.next_shop = None
        self.completed_shops = []
        self.failed_shops = []

        self.running = False
        self.status = ["Scanner ready"]

        self.scale_x = 1
        self.scale_y = 1

        self.setWindowTitle("MarketScanner Overlay")

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.Tool
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating
        )

    def update_data(
        self,
        shops,
        window,
        status,
        frame_shape,
        next_shop=None,
        completed_shops=None,
        failed_shops=None,
        running=False
    ):

        self.shops = shops
        self.shop_window = window

        self.status = (
            [status] if isinstance(status, str)
            else status
        )

        self.next_shop = next_shop
        self.completed_shops = completed_shops or []
        self.failed_shops = failed_shops or []
        self.running = running

        height, width = frame_shape[:2]

        self.scale_x = self.width() / width
        self.scale_y = self.height() / height

        self.update()

    def same_shop(self, a, b):

        if a is None or b is None:
            return False

        return (
            abs(a["x"] - b["x"]) < 10
            and abs(a["y"] - b["y"]) < 10
        )

    def get_shop_color(self, shop):

        for failed in self.failed_shops:
            if self.same_shop(shop, failed):
                return RED

        if self.same_shop(shop, self.next_shop):
            return YELLOW

        for completed in self.completed_shops:
            if self.same_shop(shop, completed):
                return GRAY

        return GREEN

    def draw_detection(self, painter, detection, color):

        x = int(detection["x"] * self.scale_x)
        y = int(detection["y"] * self.scale_y)
        w = int(detection["width"] * self.scale_x)
        h = int(detection["height"] * self.scale_y)

        padding = BOX_PADDING

        painter.setPen(QPen(color, BOX_THICKNESS))

        painter.drawRect(
            x - padding,
            y - padding,
            w + padding * 2,
            h + padding * 2
        )

    def draw_status(self, painter):

        painter.setFont(QFont("Arial", 10))

        x = 10
        y = 1200

        padding = 12
        line_height = 20

        metrics = painter.fontMetrics()

        width = max(
            metrics.horizontalAdvance(line)
            for line in self.status
        ) + padding * 2

        height = (
            len(self.status) * line_height
            + padding * 2
        )

        painter.fillRect(
            x, y, width, height,
            QColor(0, 0, 0, 180)
        )

        for i, line in enumerate(self.status):

            color = WHITE

            if i == 0:
                color = GREEN if self.running else GRAY

            elif i == 1:
                color = BLUE if self.shop_window else GREEN

            painter.setPen(color)

            painter.drawText(
                x + padding,
                y + padding + 15 + i * line_height,
                line
            )

    def paintEvent(self, event):

        painter = QPainter(self)

        for shop in self.shops:

            color = self.get_shop_color(shop)

            self.draw_detection(
                painter,
                shop,
                color
            )

        if self.shop_window:

            self.draw_detection(
                painter,
                self.shop_window,
                BLUE
            )

        self.draw_status(painter)

        painter.end()
