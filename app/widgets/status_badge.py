"""Reusable status badge and banner widgets."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel


class StatusBadge(QLabel):
    """Compact semantic status pill (neutral, success, warning, error, info)."""

    _STYLES = {
        "neutral": ("#E2E8F0", "#1E293B", "#CBD5E1"),
        "success": ("#DCFCE7", "#14532D", "#86EFAC"),
        "warning": ("#FEF3C7", "#78350F", "#F59E0B"),
        "error": ("#FEE2E2", "#991B1B", "#FCA5A5"),
        "info": ("#DBEAFE", "#1E3A8A", "#93C5FD"),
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
