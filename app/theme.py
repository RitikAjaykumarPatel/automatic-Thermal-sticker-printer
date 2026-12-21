"""SmartLabel Industrial light-mode design system stylesheet."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from config.constants import get_runtime_data_dir


def _icons_dir() -> Path:
    """Return the bundled icons directory (falling back to runtime data dir if needed)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / "icons"


def _render_ui_icon(path: Path, kind: str, color: str, size: int = 24) -> None:
    """Render a crisp antialiased UI control icon PNG using QPainter."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), size * 0.145)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    if kind == "down":
        painter.drawPolyline([
            QPointF(size * 0.22, size * 0.36),
            QPointF(size * 0.50, size * 0.66),
            QPointF(size * 0.78, size * 0.36),
        ])
    elif kind == "up":
        painter.drawPolyline([
            QPointF(size * 0.22, size * 0.64),
            QPointF(size * 0.50, size * 0.34),
            QPointF(size * 0.78, size * 0.64),
        ])
    elif kind == "check":
        pen.setWidthF(size * 0.155)
        painter.setPen(pen)
        painter.drawPolyline([
            QPointF(size * 0.22, size * 0.52),
            QPointF(size * 0.42, size * 0.72),
            QPointF(size * 0.78, size * 0.28),
        ])

    painter.end()
    pm.save(str(path), "PNG")


def _get_asset_icon_url(filename: str, kind: str = "down", color: str = "#334155") -> str:
    """Return an unquoted QSS-safe forward-slash path to a crisp PNG UI icon."""
    bundled = _icons_dir() / filename
    if bundled.is_file():
        return bundled.as_posix()

    target = bundled
    if QApplication.instance() is not None:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            _render_ui_icon(target, kind=kind, color=color)
            if target.is_file():
                return target.as_posix()
        except OSError:
            pass

        fallback = get_runtime_data_dir() / "ui_icons" / filename
        fallback.parent.mkdir(parents=True, exist_ok=True)
        if not fallback.is_file():
            _render_ui_icon(fallback, kind=kind, color=color)
        return fallback.as_posix()

    return target.as_posix()

PALETTE = {
    "bg_app": "#F4F6F9",
    "bg_sidebar": "#FFFFFF",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_inset": "#EEF2F6",
    "bg_input": "#FFFFFF",
    "border": "#CBD5E1",
    "border_strong": "#94A3B8",
    "text_primary": "#1A1B23",
    "text_secondary": "#334155",
    "text_muted": "#475569",
    "accent": "#0037B0",
    "accent_hover": "#002D93",
    "accent_pressed": "#002375",
    "accent_soft": "#E8EEFF",
    "success": "#15803D",
    "success_bg": "#DCFCE7",
    "success_text": "#14532D",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
    "warning_text": "#78350F",
    "error": "#991B1B",
    "error_bg": "#FEE2E2",
    "error_text": "#991B1B",
}


def resolve_ui_font_family() -> str:
    """Select Segoe UI Variable when available, falling back to Segoe UI and sans-serif."""
    families = set(QFontDatabase.families())
    for candidate in ("Segoe UI Variable", "Segoe UI Variable Text", "Segoe UI"):
        if candidate in families:
            return candidate
    return "Segoe UI"


def apply_theme(app: QApplication) -> None:
    """Apply Fusion base style, explicit high-contrast light QPalette, font, and QSS."""
    app.setStyle("Fusion")
    p = PALETTE
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(p["bg_app"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(p["text_primary"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(p["bg_input"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(p["bg_subtle"]))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1A1B23"))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.Text, QColor(p["text_primary"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(p["bg_card"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(p["text_primary"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(p["text_muted"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(p["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))

    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(p["text_muted"]))

    app.setPalette(pal)
    app.setFont(QFont(resolve_ui_font_family(), 10))
    app.setStyleSheet(build_stylesheet())


def build_stylesheet() -> str:
    """Return application-wide QSS implementing the SmartLabel Industrial palette."""
    p = PALETTE
    chevron_down = _get_asset_icon_url("chevron-down.png", kind="down", color="#334155")
    chevron_up = _get_asset_icon_url("chevron-up.png", kind="up", color="#334155")
    chevron_down_dis = _get_asset_icon_url("chevron-down-disabled.png", kind="down", color="#94A3B8")
    chevron_up_dis = _get_asset_icon_url("chevron-up-disabled.png", kind="up", color="#94A3B8")
    check_white = _get_asset_icon_url("check-white.png", kind="check", color="#FFFFFF")
    return f"""
    QMainWindow, QDialog, QMessageBox {{
        background-color: {p['bg_app']};
        color: {p['text_primary']};
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {p['text_primary']};
        font-family: "Segoe UI Variable", "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QLabel, QCheckBox, QRadioButton {{
        background-color: transparent;
    }}

    QFrame#Card QLabel,
    QFrame#SubCard QLabel,
    QTabWidget QLabel,
    QDialog QLabel,
    QMessageBox QLabel {{
        background-color: transparent;
        color: {p['text_primary']};
    }}

    QFrame#Sidebar {{
        background-color: {p['bg_sidebar']};
        border-right: 1px solid {p['border']};
    }}

    QFrame#TopHeader {{
        background-color: {p['bg_card']};
        border-bottom: 1px solid {p['border']};
    }}

    QFrame#Card {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}

    QFrame#SubCard {{
        background-color: {p['bg_subtle']};
        border: 1px solid #E2E8F0;
        border-radius: 8px;
    }}

    QLabel#PageTitle {{
        font-size: 20px;
        font-weight: 700;
        color: {p['text_primary']};
        background: transparent;
    }}

    QLabel#PageSubtitle {{
        font-size: 12px;
        color: {p['text_muted']};
        background: transparent;
    }}

    QLabel#NavGroupHeader {{
        font-size: 11px;
        font-weight: 700;
        color: {p['text_muted']};
        letter-spacing: 0.6px;
        padding: 8px 10px 4px 10px;
        background: transparent;
    }}

    QPushButton#AdminHeadingLockButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 3px;
    }}
    QPushButton#AdminHeadingLockButton:hover {{
        background-color: #E2E8F0;
        border-color: {p['border_strong']};
    }}
    QPushButton#AdminHeadingLockButton:pressed {{
        background-color: #CBD5E1;
    }}

    QLabel#SectionTitle {{
        font-size: 14px;
        font-weight: 700;
        color: {p['text_primary']};
        background: transparent;
    }}

    QLabel#FieldLabel {{
        font-size: 11px;
        font-weight: 700;
        color: {p['text_secondary']};
        letter-spacing: 0.3px;
        background: transparent;
    }}

    QLabel#MonoValue {{
        font-family: "Consolas", "Courier New", monospace;
        font-size: 13px;
        font-weight: 700;
        color: {p['text_primary']};
        background: transparent;
    }}

    QPushButton#NavButton {{
        text-align: left;
        padding: 10px 12px;
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: {p['text_secondary']};
        font-weight: 600;
        font-size: 13px;
    }}
    QPushButton#NavButton:hover {{
        background-color: {p['bg_inset']};
        color: {p['text_primary']};
    }}
    QPushButton#NavButton:checked {{
        background-color: {p['accent_soft']};
        color: {p['accent']};
        font-weight: 700;
    }}

    QPushButton#AdminLockButton {{
        background-color: #FEF2F2;
        color: {p['error']};
        border: 1px solid #FCA5A5;
        border-radius: 8px;
        padding: 10px 12px;
        font-weight: 700;
    }}
    QPushButton#AdminLockButton:hover {{
        background-color: #FEE2E2;
    }}

    QPushButton#AdminLoginButton {{
        background-color: {p['bg_card']};
        color: {p['text_primary']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 10px 12px;
        font-weight: 700;
    }}
    QPushButton#AdminLoginButton:hover {{
        background-color: {p['bg_inset']};
        border-color: {p['accent']};
    }}

    QPushButton {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 7px 14px;
        font-weight: 600;
        color: {p['text_primary']};
        outline: none;
    }}
    QPushButton:hover {{
        background-color: #F1F5F9;
        border-color: {p['text_muted']};
        color: #111827;
    }}
    QPushButton:pressed {{
        background-color: #E2E8F0;
        color: #111827;
    }}
    QPushButton:disabled {{
        background-color: #F1F5F9;
        color: {p['text_muted']};
        border-color: {p['border']};
    }}

    QPushButton#PrimaryButton {{
        background-color: {p['accent']};
        color: #FFFFFF;
        border: 1px solid {p['accent']};
        border-radius: 8px;
        padding: 10px 18px;
        font-size: 14px;
        font-weight: 700;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p['accent_hover']};
        border-color: {p['accent_hover']};
        color: #FFFFFF;
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: {p['accent_pressed']};
        border-color: {p['accent_pressed']};
        color: #FFFFFF;
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: #E2E8F0;
        border-color: {p['border']};
        color: {p['text_muted']};
    }}

    QPushButton#DangerButton {{
        background-color: #FEF2F2;
        color: {p['error']};
        border: 1px solid #FCA5A5;
        border-radius: 8px;
    }}
    QPushButton#DangerButton:hover {{
        background-color: #FEE2E2;
        border-color: #F87171;
    }}
    QPushButton#DangerButton:disabled {{
        background-color: #F1F5F9;
        color: {p['text_muted']};
        border-color: {p['border']};
    }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p['bg_input']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 6px 10px;
        color: {p['text_primary']};
        min-height: 22px;
    }}
    QComboBox {{
        padding: 6px 34px 6px 10px;
    }}
    QComboBox:editable {{
        padding: 5px 34px 5px 10px;
    }}
    QComboBox QLineEdit {{
        border: none;
        padding: 0px;
        margin: 0px;
        background-color: transparent;
        color: {p['text_primary']};
        min-height: 20px;
    }}
    QSpinBox, QDoubleSpinBox {{
        padding: 6px 30px 6px 10px;
    }}
    QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
        border-color: #64748B;
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 2px solid {p['accent']};
        padding: 5px 9px;
    }}
    QComboBox:focus {{
        padding: 5px 33px 5px 9px;
    }}
    QComboBox:editable:focus {{
        padding: 4px 33px 4px 9px;
    }}
    QSpinBox:focus, QDoubleSpinBox:focus {{
        padding: 5px 29px 5px 9px;
    }}
    QLineEdit:read-only {{
        background-color: {p['bg_subtle']};
        color: {p['text_primary']};
        border-color: {p['border']};
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        background-color: #F1F5F9;
        color: {p['text_muted']};
        border-color: {p['border']};
    }}
    QComboBox::drop-down {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 30px;
        border: none;
        border-left: 1px solid #E2E8F0;
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
        background-color: #F8FAFC;
        margin: 1px;
    }}
    QComboBox::drop-down:hover {{
        background-color: #EEF2F6;
    }}
    QComboBox::drop-down:pressed {{
        background-color: #E2E8F0;
    }}
    QComboBox::drop-down:focus {{
        margin: 2px;
        border-top-right-radius: 6px;
        border-bottom-right-radius: 6px;
    }}
    QComboBox::drop-down:disabled {{
        background-color: #F1F5F9;
        border-left-color: #E2E8F0;
    }}
    QComboBox::down-arrow {{
        image: url({chevron_down});
        width: 12px;
        height: 12px;
    }}
    QComboBox::down-arrow:disabled {{
        image: url({chevron_down_dis});
    }}
    QComboBox QAbstractItemView {{
        background-color: {p['bg_card']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 4px;
        outline: 0;
        selection-background-color: {p['accent_soft']};
        selection-color: {p['accent']};
    }}
    QComboBox QAbstractItemView::item {{
        padding: 7px 10px;
        border-radius: 5px;
        min-height: 20px;
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 26px;
        border: none;
        border-left: 1px solid #E2E8F0;
        border-bottom: 1px solid #E2E8F0;
        border-top-right-radius: 7px;
        background-color: #F8FAFC;
        margin-top: 1px;
        margin-right: 1px;
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 26px;
        border: none;
        border-left: 1px solid #E2E8F0;
        border-bottom-right-radius: 7px;
        background-color: #F8FAFC;
        margin-bottom: 1px;
        margin-right: 1px;
    }}
    QSpinBox::up-button:focus, QDoubleSpinBox::up-button:focus {{
        margin-top: 2px;
        margin-right: 2px;
        border-top-right-radius: 6px;
    }}
    QSpinBox::down-button:focus, QDoubleSpinBox::down-button:focus {{
        margin-bottom: 2px;
        margin-right: 2px;
        border-bottom-right-radius: 6px;
    }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: #EEF2F6;
    }}
    QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
    QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {{
        background-color: #E2E8F0;
    }}
    QSpinBox::up-button:disabled, QDoubleSpinBox::up-button:disabled,
    QSpinBox::down-button:disabled, QDoubleSpinBox::down-button:disabled {{
        background-color: #F1F5F9;
        border-left-color: #E2E8F0;
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url({chevron_up});
        width: 10px;
        height: 10px;
    }}
    QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled {{
        image: url({chevron_up_dis});
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url({chevron_down});
        width: 10px;
        height: 10px;
    }}
    QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled {{
        image: url({chevron_down_dis});
    }}

    QLineEdit#SearchInput {{
        font-size: 16px;
        font-weight: 600;
        padding: 10px 12px;
    }}
    QLineEdit#SearchInput:focus {{
        padding: 9px 11px;
    }}

    QSpinBox#QuantityInput {{
        font-size: 18px;
        font-weight: 700;
        padding: 8px 34px 8px 12px;
    }}
    QSpinBox#QuantityInput:focus {{
        padding: 7px 33px 7px 11px;
    }}

    QTableWidget {{
        background-color: {p['bg_card']};
        alternate-background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        gridline-color: #F1F5F9;
        selection-background-color: {p['accent_soft']};
        selection-color: {p['text_primary']};
        outline: 0;
    }}
    QTableWidget::item {{
        padding: 6px 8px;
    }}
    QHeaderView {{
        background-color: {p['bg_subtle']};
        border: none;
        border-bottom: 1px solid #E2E8F0;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
    }}
    QHeaderView::section {{
        background-color: {p['bg_subtle']};
        color: {p['text_secondary']};
        font-weight: 700;
        font-size: 11px;
        text-transform: uppercase;
        padding: 9px 10px;
        border: none;
        border-right: 1px solid #EEF2F6;
        border-bottom: 1px solid #E2E8F0;
    }}

    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: 10px;
        border-top-left-radius: 0px;
        background-color: {p['bg_card']};
        top: -1px;
    }}
    QTabBar::tab {{
        background-color: {p['bg_inset']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-bottom: none;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        padding: 9px 15px;
        margin-right: 4px;
        font-weight: 600;
    }}
    QTabBar::tab:hover {{
        background-color: #E2E8F0;
        color: {p['text_primary']};
    }}
    QTabBar::tab:selected {{
        background-color: {p['bg_card']};
        color: {p['accent']};
        font-weight: 700;
        border-bottom: 2px solid {p['bg_card']};
    }}

    QScrollArea, QScrollArea > QWidget > QWidget {{
        border: none;
        background-color: transparent;
    }}

    QWidget#TransparentContainer {{
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 2px 1px 2px 1px;
    }}
    QScrollBar::handle:vertical {{
        background: #CBD5E1;
        border-radius: 3px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #94A3B8;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
        margin: 1px 2px 1px 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: #CBD5E1;
        border-radius: 3px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: #94A3B8;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: transparent;
        width: 0px;
    }}

    QCheckBox {{
        spacing: 9px;
        font-weight: 500;
        color: {p['text_primary']};
        background-color: transparent;
        padding: 2px 0px;
    }}
    QCheckBox::indicator {{
        width: 17px;
        height: 17px;
        border-radius: 4px;
        border: 1.5px solid #94A3B8;
        background-color: #FFFFFF;
    }}
    QCheckBox::indicator:hover {{
        border-color: {p['accent']};
        background-color: #F8FAFC;
    }}
    QCheckBox::indicator:checked {{
        border-color: {p['accent']};
        background-color: {p['accent']};
        image: url({check_white});
    }}
    QCheckBox::indicator:checked:hover {{
        border-color: {p['accent_hover']};
        background-color: {p['accent_hover']};
    }}
    QCheckBox::indicator:disabled {{
        border-color: {p['border']};
        background-color: #F1F5F9;
    }}
    QCheckBox:disabled {{
        color: {p['text_muted']};
    }}

    QPlainTextEdit {{
        background-color: #0F172A;
        color: #E2E8F0;
        border-radius: 8px;
        padding: 10px;
        font-family: "Consolas", monospace;
        font-size: 12px;
    }}

    QToolTip {{
        background-color: #1A1B23;
        color: #FFFFFF;
        border: none;
        padding: 6px 8px;
        border-radius: 6px;
        font-size: 12px;
    }}
    """
