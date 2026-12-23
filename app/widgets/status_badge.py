"""Reusable theme-aware status badge widget."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from app.theme import get_badge_colors


class StatusBadge(QLabel):
    """Compact semantic status pill (neutral, success, warning, error, info)."""

    def __init__(self, text: str = "", variant: str = "neutral") -> None:
        super().__init__(text)
        self._variant: str = variant
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status(text, variant)

    def set_status(self, text: str, variant: str = "neutral") -> None:
        self._variant = variant
        bg, fg, border = get_badge_colors(variant)
        self.setText(text)
        self.setStyleSheet(
            f"""
            QLabel {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {border};
                border-radius: 11px;
                padding: 2px 9px;
                font-size: 11px;
                font-weight: 700;
            }}
            """
        )

    def refresh_theme(self) -> None:
        """Re-apply colors for the currently active Light/Dark theme."""
        self.set_status(self.text(), self._variant)
