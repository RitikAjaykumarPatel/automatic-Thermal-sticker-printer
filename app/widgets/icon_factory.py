"""Clean programmatic vector icons rendered with QPainter."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap


def make_nav_icon(kind: str, color: str = "#434655", size: int = 18) -> QIcon:
    """Create a crisp monochrome vector QIcon for navigation, themes, and buttons."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), max(1.3, size * 0.09))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    s = size / 18.0

    def p(x: float, y: float) -> QPointF:
        return QPointF(x * s, y * s)

    def r(x: float, y: float, w: float, h: float) -> QRectF:
        return QRectF(x * s, y * s, w * s, h * s)

    if kind in ("dashboard", "print"):
        painter.drawRect(r(5, 2.5, 8, 4))
        painter.drawRoundedRect(r(2.5, 6.5, 13, 6), 1.2 * s, 1.2 * s)
        painter.drawRect(r(5, 10.5, 8, 4.5))
    elif kind in ("data", "excel"):
        painter.drawRoundedRect(r(3, 2.5, 12, 13), 1.4 * s, 1.4 * s)
        painter.drawLine(p(3, 6.5), p(15, 6.5))
        painter.drawLine(p(3, 10.5), p(15, 10.5))
        painter.drawLine(p(8.5, 6.5), p(8.5, 15.5))
    elif kind == "designer":
        painter.drawRoundedRect(r(2.5, 3.5, 13, 11), 1.5 * s, 1.5 * s)
        painter.drawLine(p(2.5, 7.0), p(15.5, 7.0))
        painter.drawLine(p(11.5, 7.0), p(11.5, 14.5))
    elif kind == "barcode":
        for x, w in ((3.0, 1.2), (5.5, 0.8), (7.5, 1.6), (10.5, 0.8), (12.5, 1.2), (14.8, 0.6)):
            painter.drawLine(p(x, 3.5), p(x, 14.5))
            if w > 1.3:
                painter.drawLine(p(x + 0.6, 3.5), p(x + 0.6, 14.5))
    elif kind == "printer":
        painter.drawRect(r(5, 2.5, 8, 4))
        painter.drawRoundedRect(r(2.5, 6.5, 13, 6), 1.2 * s, 1.2 * s)
        painter.drawRect(r(5, 10.5, 8, 5))
    elif kind == "history":
        painter.drawEllipse(r(2.8, 2.8, 12.4, 12.4))
        painter.drawLine(p(9, 5.5), p(9, 9.2))
        painter.drawLine(p(9, 9.2), p(11.8, 10.8))
    elif kind == "lock":
        painter.drawRoundedRect(r(4, 8.2, 10, 7.0), 1.5 * s, 1.5 * s)
        painter.drawArc(r(6, 3, 6, 8), 0, 180 * 16)
        painter.drawLine(p(6, 7), p(6, 8.2))
        painter.drawLine(p(12, 7), p(12, 8.2))
    elif kind == "unlock":
        painter.drawRoundedRect(r(3.5, 8.2, 10, 7.0), 1.5 * s, 1.5 * s)
        painter.drawArc(r(8.0, 2.5, 6, 7.5), 0, 175 * 16)
        painter.drawLine(p(8.0, 6.2), p(8.0, 8.2))
    elif kind == "sun":
        painter.drawEllipse(r(6.2, 6.2, 5.6, 5.6))
        for ray in (
            (9, 2.2, 9, 4.0),
            (9, 14.0, 9, 15.8),
            (2.2, 9, 4.0, 9),
            (14.0, 9, 15.8, 9),
            (4.2, 4.2, 5.5, 5.5),
            (12.5, 12.5, 13.8, 13.8),
            (13.8, 4.2, 12.5, 5.5),
            (5.5, 12.5, 4.2, 13.8),
        ):
            painter.drawLine(p(ray[0], ray[1]), p(ray[2], ray[3]))
    elif kind == "moon":
        painter.drawArc(r(4.0, 3.0, 10.5, 12.0), 40 * 16, 250 * 16)
        painter.drawArc(r(7.2, 2.6, 9.0, 9.4), 115 * 16, 175 * 16)
    elif kind == "auto":
        painter.drawRoundedRect(r(2.8, 3.5, 12.4, 8.5), 1.5 * s, 1.5 * s)
        painter.drawLine(p(9, 12.0), p(9, 14.8))
        painter.drawLine(p(6.0, 14.8), p(12.0, 14.8))
    elif kind in ("shield", "settings"):
        painter.drawPolygon([
            p(9, 2.2),
            p(14.5, 4.5),
            p(13.8, 10.5),
            p(9, 15.6),
            p(4.2, 10.5),
            p(3.5, 4.5),
        ])
    else:
        painter.drawEllipse(r(6.2, 6.2, 5.6, 5.6))
        painter.drawEllipse(r(3.0, 3.0, 12.0, 12.0))

    painter.end()
    return QIcon(pm)
