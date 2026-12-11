"""Reusable status badge and banner widgets."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel


class StatusBadge(QLabel):
    """Compact semantic status pill (neutral, success, warning, error, info)."""

    _STYLES = {
        "neutral": ("#F1F5F9", "#475569", "#CBD5E1"),
        "success": ("#DCFCE7", "#15803D", "#86EFAC"),
        "warning": ("#FEF3C7", "#B45309", "#FCD34D"),
        "error": ("#FEE2E2", "#DC2626", "#FCA5A5"),
        "info": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
    }

    def __init__(self, text: str = "", variant: str = "neutral") -> None:
        super().__init__(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_status(text, variant)

    def set_status(self, text: str, variant: str = "neutral") -> None:
        bg, fg, border = self._STYLES.get(variant, self._STYLES["neutral"])
        self.setText(text)
        self.setStyleSheet(
            f"""
            QLabel {{
                background-color: {bg};
                color: {fg};
                border: 1px solid {border};
                border-radius: 12px;
                padding: 3px 10px;
                font-size: 11px;
                font-weight: 700;
            }}
            """
        )
