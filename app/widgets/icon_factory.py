"""Clean programmatic vector icons rendered with QPainter."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap


def make_nav_icon(kind: str, color: str = "#434655", size: int = 18) -> QIcon:
    """Create a crisp monochrome vector QIcon for navigation and buttons."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    if kind == "dashboard" or kind == "print":
        painter.drawRect(QRectF(5, 2.5, 8, 4))
        painter.drawRoundedRect(QRectF(2.5, 6.5, 13, 6), 1.2, 1.2)
        painter.drawRect(QRectF(5, 10.5, 8, 4.5))
    elif kind == "data" or kind == "excel":
        painter.drawRoundedRect(QRectF(3, 2.5, 12, 13), 1.4, 1.4)
        painter.drawLine(QPointF(3, 6.5), QPointF(15, 6.5))
        painter.drawLine(QPointF(3, 10.5), QPointF(15, 10.5))
        painter.drawLine(QPointF(8.5, 6.5), QPointF(8.5, 15.5))
    elif kind == "designer":
        painter.drawRoundedRect(QRectF(2.5, 3.5, 13, 11), 1.5, 1.5)
        painter.drawLine(QPointF(2.5, 7.0), QPointF(15.5, 7.0))
        painter.drawLine(QPointF(11.5, 7.0), QPointF(11.5, 14.5))
    elif kind == "barcode":
        for x, w in ((3.0, 1.2), (5.5, 0.8), (7.5, 1.6), (10.5, 0.8), (12.5, 1.2), (14.8, 0.6)):
            painter.drawLine(QPointF(x, 3.5), QPointF(x, 14.5))
            if w > 1.3:
                painter.drawLine(QPointF(x + 0.6, 3.5), QPointF(x + 0.6, 14.5))
    elif kind == "printer":
        painter.drawRect(QRectF(5, 2.5, 8, 4))
        painter.drawRoundedRect(QRectF(2.5, 6.5, 13, 6), 1.2, 1.2)
        painter.drawRect(QRectF(5, 10.5, 8, 5))
    elif kind == "history":
        painter.drawEllipse(QRectF(2.8, 2.8, 12.4, 12.4))
        painter.drawLine(QPointF(9, 5.5), QPointF(9, 9.2))
        painter.drawLine(QPointF(9, 9.2), QPointF(11.8, 10.8))
    elif kind == "lock":
        painter.drawRoundedRect(QRectF(4, 8.2, 10, 7.0), 1.5, 1.5)
        painter.drawArc(QRectF(6, 3, 6, 8), 0, 180 * 16)
        painter.drawLine(QPointF(6, 7), QPointF(6, 8.2))
        painter.drawLine(QPointF(12, 7), QPointF(12, 8.2))
    elif kind == "unlock":
        painter.drawRoundedRect(QRectF(3.5, 8.2, 10, 7.0), 1.5, 1.5)
        painter.drawArc(QRectF(8.0, 2.5, 6, 7.5), 0, 175 * 16)
        painter.drawLine(QPointF(8.0, 6.2), QPointF(8.0, 8.2))
    elif kind == "shield" or kind == "settings":
        painter.drawPolygon([
            QPointF(9, 2.2),
            QPointF(14.5, 4.5),
            QPointF(13.8, 10.5),
            QPointF(9, 15.6),
            QPointF(4.2, 10.5),
            QPointF(3.5, 4.5),
        ])
    else:
        painter.drawEllipse(QRectF(6.2, 6.2, 5.6, 5.6))
        painter.drawEllipse(QRectF(3.0, 3.0, 12.0, 12.0))

    painter.end()
    return QIcon(pm)
