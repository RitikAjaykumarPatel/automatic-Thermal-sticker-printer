"""Clean programmatic vector icons rendered with QPainter."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap


def make_nav_icon(kind: str, color: str = "#475569", size: int = 18) -> QIcon:
    """Create a crisp monochrome vector QIcon for sidebar navigation."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    if kind == "dashboard":
        painter.drawRoundedRect(QRectF(2.5, 2.5, 5.5, 5.5), 1.2, 1.2)
        painter.drawRoundedRect(QRectF(10, 2.5, 5.5, 5.5), 1.2, 1.2)
        painter.drawRoundedRect(QRectF(2.5, 10, 5.5, 5.5), 1.2, 1.2)
        painter.drawRoundedRect(QRectF(10, 10, 5.5, 5.5), 1.2, 1.2)
    elif kind == "data":
        painter.drawEllipse(QRectF(3, 2.5, 12, 4))
        painter.drawLine(QPointF(3, 4.5), QPointF(3, 13.5))
        painter.drawLine(QPointF(15, 4.5), QPointF(15, 13.5))
        painter.drawArc(QRectF(3, 7.2, 12, 4), 180 * 16, 180 * 16)
        painter.drawArc(QRectF(3, 11.5, 12, 4), 180 * 16, 180 * 16)
    elif kind == "designer":
        painter.drawRoundedRect(QRectF(2.5, 3.5, 13, 11), 1.5, 1.5)
        painter.drawLine(QPointF(2.5, 7.2), QPointF(15.5, 7.2))
        painter.drawLine(QPointF(5.5, 10.5), QPointF(12.5, 10.5))
    elif kind == "colours":
        painter.drawEllipse(QRectF(2.5, 2.5, 13, 13))
        painter.drawEllipse(QRectF(6, 5.5, 2.2, 2.2))
        painter.drawEllipse(QRectF(10, 6.2, 2.2, 2.2))
        painter.drawEllipse(QRectF(6.5, 10, 2.2, 2.2))
    elif kind == "printer":
        painter.drawRect(QRectF(5, 2.5, 8, 4))
        painter.drawRoundedRect(QRectF(2.5, 6.5, 13, 6), 1.2, 1.2)
        painter.drawRect(QRectF(5, 10.5, 8, 5))
    elif kind == "history":
        painter.drawEllipse(QRectF(2.8, 2.8, 12.4, 12.4))
        painter.drawLine(QPointF(9, 5.5), QPointF(9, 9.2))
        painter.drawLine(QPointF(9, 9.2), QPointF(11.8, 10.8))
    else:  # settings
        painter.drawEllipse(QRectF(6.2, 6.2, 5.6, 5.6))
        painter.drawEllipse(QRectF(3.0, 3.0, 12.0, 12.0))

    painter.end()
    return QIcon(pm)
