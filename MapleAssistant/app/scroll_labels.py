from PySide6.QtGui import QColor, QPainter, QPen, QFont
from PySide6.QtCore import Qt

COLORS = {"red": "#ff727b", "yellow": "#ffda59", "green": "#5ef39b", "gray": "#c1cad6"}


def paint_labels(widget, values):
    if not values:
        return
    p = QPainter(widget)
    try:
        for v in values:
            x, y, w, h = v["box"]
            x, y, w, h = (
                round(x * widget.scale_x),
                round(y * widget.scale_y),
                round(w * widget.scale_x),
                round(h * widget.scale_y),
            )
            color = QColor(COLORS[v["tone"]])
            font = QFont("Segoe UI")
            font.setPixelSize(max(10, min(15, h // 3)))
            font.setBold(True)
            p.setFont(font)
            fm = p.fontMetrics()
            top = v["top"]
            bottom = v["bottom"]
            width = max(fm.horizontalAdvance(s) for s in (top, bottom)) + 26
            height = min(h, 2 * fm.height() + 8)
            left = x - round(0.24 * w) - width - 10
            if left < 0:
                left = x + w + round(0.16 * w) + 5
            if left + width > widget.width():
                left = max(0, x - round(0.24 * w) - width - 10)
                width = x - round(0.24 * w) - left - 5
                if width < 60:
                    continue
            y += (h - height) // 2
            p.fillRect(left, y, width, height, QColor(13, 20, 30, 242))
            p.fillRect(left, y, 4, height, color)
            if v["tone"] == "green":
                p.setPen(QPen(color, 2))
                p.drawRect(left, y, width, height)
            for i, line in enumerate((top, bottom)):
                p.setPen(color if i else QColor("#f2f6fc"))
                p.drawText(
                    left + 12,
                    y + i * (height // 2),
                    width - 16,
                    height // 2,
                    Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                    fm.elidedText(line, Qt.TextElideMode.ElideRight, width - 16),
                )
    finally:
        p.end()
