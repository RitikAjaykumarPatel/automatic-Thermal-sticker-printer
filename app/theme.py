"""SmartLabel global theme system: Light (Blue), Dark (Yellow), and Auto (Windows system)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from config.constants import get_runtime_data_dir
from models.settings import ThemeMode

LIGHT_PALETTE: dict[str, str] = {
    "bg_app": "#F3F5F8",
    "bg_nav": "#FFFFFF",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_inset": "#EEF2F6",
    "bg_hover": "#F1F5F9",
    "bg_pressed": "#E2E8F0",
    "bg_input": "#FFFFFF",
    "bg_input_disabled": "#F1F5F9",
    "bg_preview_well": "#EEF2F6",
    "bg_console": "#0F172A",
    "fg_console": "#E2E8F0",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "border_hover": "#94A3B8",
    "text_primary": "#111827",
    "text_secondary": "#334155",
    "text_muted": "#64748B",
    "text_disabled": "#94A3B8",
    "accent": "#1D4ED8",
    "accent_hover": "#1E40AF",
    "accent_pressed": "#1E3A8A",
    "accent_soft": "#EAF1FF",
    "accent_text": "#1D4ED8",
    "on_accent": "#FFFFFF",
    "success": "#15803D",
    "success_bg": "#DCFCE7",
    "success_text": "#14532D",
    "success_border": "#86EFAC",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
    "warning_text": "#78350F",
    "warning_border": "#FCD34D",
    "error": "#B91C1C",
    "error_bg": "#FEE2E2",
    "error_text": "#991B1B",
    "error_border": "#FCA5A5",
    "info": "#1D4ED8",
    "info_bg": "#DBEAFE",
    "info_text": "#1E3A8A",
    "info_border": "#93C5FD",
    "neutral_bg": "#E2E8F0",
    "neutral_text": "#1E293B",
    "neutral_border": "#CBD5E1",
    "scrollbar": "#CBD5E1",
    "scrollbar_hover": "#94A3B8",
    "tooltip_bg": "#111827",
    "tooltip_text": "#FFFFFF",
    "danger_btn_bg": "#FEF2F2",
    "danger_btn_hover": "#FEE2E2",
    "danger_btn_border": "#FCA5A5",
}

DARK_PALETTE: dict[str, str] = {
    "bg_app": "#0D0E11",
    "bg_nav": "#14161B",
    "bg_card": "#171920",
    "bg_subtle": "#1E212A",
    "bg_inset": "#111318",
    "bg_hover": "#232732",
    "bg_pressed": "#2C313E",
    "bg_input": "#1E212A",
    "bg_input_disabled": "#15171D",
    "bg_preview_well": "#101217",
    "bg_console": "#0B0C0F",
    "fg_console": "#E5E7EB",
    "border": "#272B36",
    "border_strong": "#373D4C",
    "border_hover": "#4B5366",
    "text_primary": "#F3F4F6",
    "text_secondary": "#D1D5DB",
    "text_muted": "#9CA3AF",
    "text_disabled": "#6B7280",
    "accent": "#F2C94C",
    "accent_hover": "#F7D66A",
    "accent_pressed": "#D9AE34",
    "accent_soft": "#2B2512",
    "accent_text": "#F5D05A",
    "on_accent": "#111215",
    "success": "#4ADE80",
    "success_bg": "#12291C",
    "success_text": "#86EFAC",
    "success_border": "#1F5B37",
    "warning": "#FBBF24",
    "warning_bg": "#2B220E",
    "warning_text": "#FDE68A",
    "warning_border": "#6B5016",
    "error": "#F87171",
    "error_bg": "#2E1518",
    "error_text": "#FECACA",
    "error_border": "#7F232B",
    "info": "#60A5FA",
    "info_bg": "#142238",
    "info_text": "#BFDBFE",
    "info_border": "#23426B",
    "neutral_bg": "#252933",
    "neutral_text": "#E5E7EB",
    "neutral_border": "#363C4A",
    "scrollbar": "#363C4A",
    "scrollbar_hover": "#4B5366",
    "tooltip_bg": "#262A34",
    "tooltip_text": "#F3F4F6",
    "danger_btn_bg": "#2E1518",
    "danger_btn_hover": "#3E1B20",
    "danger_btn_border": "#7F232B",
}

# Backwards-compatible default reference; prefer get_palette() for active theme colors.
PALETTE = LIGHT_PALETTE

_active_theme_mode: ThemeMode = ThemeMode.AUTO
_active_theme_name: str = "light"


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

    if QApplication.instance() is not None:
        fallback = get_runtime_data_dir() / "ui_icons" / filename
        fallback.parent.mkdir(parents=True, exist_ok=True)
        if not fallback.is_file():
            _render_ui_icon(fallback, kind=kind, color=color)
        return fallback.as_posix()

    return bundled.as_posix()


def detect_windows_prefers_dark() -> bool:
    """Return True if Windows (or Qt style hints) currently prefers dark appearance."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            ) as key:
                val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                return int(val) == 0
        except OSError:
            pass

    app = QApplication.instance()
    if isinstance(app, QApplication):
        try:
            scheme = app.styleHints().colorScheme()
            if scheme == Qt.ColorScheme.Dark:
                return True
            if scheme == Qt.ColorScheme.Light:
                return False
        except AttributeError:
            pass
    return False


def resolve_effective_theme(mode: ThemeMode) -> str:
    """Resolve ThemeMode enum into concrete 'light' or 'dark'."""
    if mode == ThemeMode.DARK:
        return "dark"
    if mode == ThemeMode.LIGHT:
        return "light"
    return "dark" if detect_windows_prefers_dark() else "light"


def get_active_theme_mode() -> ThemeMode:
    return _active_theme_mode


def get_active_theme_name() -> str:
    return _active_theme_name


def get_palette(theme_name: Optional[str] = None) -> dict[str, str]:
    name = theme_name or _active_theme_name
    return DARK_PALETTE if name == "dark" else LIGHT_PALETTE


def get_badge_colors(variant: str) -> tuple[str, str, str]:
    """Return (bg, fg, border) colors for semantic StatusBadge pills in the active theme."""
    p = get_palette()
    mapping = {
        "neutral": (p["neutral_bg"], p["neutral_text"], p["neutral_border"]),
        "success": (p["success_bg"], p["success_text"], p["success_border"]),
        "warning": (p["warning_bg"], p["warning_text"], p["warning_border"]),
        "error": (p["error_bg"], p["error_text"], p["error_border"]),
        "info": (p["info_bg"], p["info_text"], p["info_border"]),
    }
    return mapping.get(variant, mapping["neutral"])


def get_alert_colors(variant: str) -> tuple[str, str, str]:
    """Return (bg, fg, border) colors for alert banners in the active theme."""
    return get_badge_colors(variant)


def resolve_ui_font_family() -> str:
    """Select Segoe UI Variable when available, falling back to Segoe UI."""
    families = set(QFontDatabase.families())
    for candidate in ("Segoe UI Variable", "Segoe UI Variable Text", "Segoe UI"):
        if candidate in families:
            return candidate
    return "Segoe UI"


def apply_theme(app: QApplication, mode: Optional[ThemeMode] = None) -> str:
    """Apply Fusion style, theme palette, Segoe UI Variable font, and global QSS.

    Returns the resolved concrete theme name ('light' or 'dark').
    """
    global _active_theme_mode, _active_theme_name
    if mode is not None:
        _active_theme_mode = mode
    _active_theme_name = resolve_effective_theme(_active_theme_mode)

    app.setStyle("Fusion")
    p = get_palette(_active_theme_name)
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(p["bg_app"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(p["text_primary"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(p["bg_input"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(p["bg_subtle"]))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(p["tooltip_bg"]))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(p["tooltip_text"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(p["text_primary"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(p["bg_card"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(p["text_primary"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(p["text_muted"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(p["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(p["on_accent"]))
    pal.setColor(QPalette.ColorRole.Link, QColor(p["accent_text"]))

    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(p["text_disabled"]))

    app.setPalette(pal)
    app.setFont(QFont(resolve_ui_font_family(), 10))
    app.setStyleSheet(build_stylesheet(_active_theme_name))
    return _active_theme_name


def build_stylesheet(theme_name: Optional[str] = None) -> str:
    """Return complete application-wide QSS for Light (Blue) or Dark (Yellow) theme."""
    active = theme_name or _active_theme_name
    p = get_palette(active)
    is_dark = active == "dark"

    if is_dark:
        chevron_down = _get_asset_icon_url("chevron-down-dark.png", kind="down", color="#D1D5DB")
        chevron_up = _get_asset_icon_url("chevron-up-dark.png", kind="up", color="#D1D5DB")
        chevron_down_dis = _get_asset_icon_url("chevron-down-dark-dis.png", kind="down", color="#6B7280")
        chevron_up_dis = _get_asset_icon_url("chevron-up-dark-dis.png", kind="up", color="#6B7280")
        check_mark = _get_asset_icon_url("check-dark-on-yellow.png", kind="check", color="#111215")
    else:
        chevron_down = _get_asset_icon_url("chevron-down.png", kind="down", color="#334155")
        chevron_up = _get_asset_icon_url("chevron-up.png", kind="up", color="#334155")
        chevron_down_dis = _get_asset_icon_url("chevron-down-disabled.png", kind="down", color="#94A3B8")
        chevron_up_dis = _get_asset_icon_url("chevron-up-disabled.png", kind="up", color="#94A3B8")
        check_mark = _get_asset_icon_url("check-white.png", kind="check", color="#FFFFFF")

    return f"""
    QMainWindow, QDialog, QMessageBox {{
        background-color: {p['bg_app']};
        color: {p['text_primary']};
        font-family: "Segoe UI Variable", "Segoe UI Variable Text", "Segoe UI", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {p['text_primary']};
        font-family: "Segoe UI Variable", "Segoe UI Variable Text", "Segoe UI", sans-serif;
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

    /* Top full-width navigation bar */
    QFrame#TopNavBar {{
        background-color: {p['bg_nav']};
        border-bottom: 1px solid {p['border']};
    }}

    QFrame#NavDivider {{
        background-color: {p['border']};
        border: none;
    }}

    QLabel#BrandBadge {{
        background-color: {p['accent']};
        color: {p['on_accent']};
        font-weight: 800;
        font-size: 13px;
        border-radius: 8px;
    }}

    QLabel#BrandTitle {{
        font-size: 16px;
        font-weight: 800;
        color: {p['text_primary']};
        background: transparent;
    }}

    QLabel#AdminGroupLabel {{
        font-size: 10px;
        font-weight: 700;
        color: {p['text_muted']};
        letter-spacing: 0.7px;
        padding-left: 2px;
        background: transparent;
    }}

    QFrame#AdminNavGroup {{
        background-color: {p['bg_subtle']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}

    QPushButton#TopNavButton {{
        text-align: center;
        padding: 5px 9px;
        border-radius: 7px;
        border: 1px solid transparent;
        background-color: transparent;
        color: {p['text_secondary']};
        font-weight: 600;
        font-size: 12px;
    }}
    QPushButton#TopNavButton:hover {{
        background-color: {p['bg_hover']};
        color: {p['text_primary']};
    }}
    QPushButton#TopNavButton:checked {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
        font-weight: 700;
    }}

    QPushButton#AdminHeadingLockButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        padding: 3px;
    }}
    QPushButton#AdminHeadingLockButton:hover {{
        background-color: {p['bg_hover']};
        border-color: {p['border_strong']};
    }}
    QPushButton#AdminHeadingLockButton:pressed {{
        background-color: {p['bg_pressed']};
    }}

    QPushButton#ThemeToggleButton {{
        background-color: {p['bg_subtle']};
        color: {p['text_secondary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 5px 10px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#ThemeToggleButton:hover {{
        background-color: {p['bg_hover']};
        border-color: {p['border_hover']};
        color: {p['text_primary']};
    }}

    /* Cards & surfaces */
    QFrame#Card {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border']};
        border-radius: 12px;
    }}

    QFrame#SubCard {{
        background-color: {p['bg_subtle']};
        border: 1px solid {p['border']};
        border-radius: 8px;
    }}

    QFrame#PreviewWell {{
        background-color: {p['bg_preview_well']};
        border: 1px solid {p['border']};
        border-radius: 10px;
    }}

    QFrame#StickerCanvasFrame {{
        background-color: #FFFFFF;
        border: 1px solid #94A3B8;
        border-radius: 2px;
    }}

    QFrame#ThemeOptionCard {{
        background-color: {p['bg_card']};
        border: 1.5px solid {p['border']};
        border-radius: 12px;
    }}
    QFrame#ThemeOptionCard:hover {{
        border-color: {p['border_hover']};
    }}
    QFrame#ThemeOptionCard[selected="true"] {{
        border: 2px solid {p['accent']};
        background-color: {p['accent_soft']};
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
        letter-spacing: 0.4px;
        background: transparent;
    }}

    QLabel#AccentText {{
        font-weight: 700;
        color: {p['accent_text']};
        background: transparent;
    }}

    QLabel#ErrorText {{
        font-weight: 600;
        color: {p['error_text']};
        background: transparent;
    }}

    QLabel#MonoValue {{
        font-family: "Consolas", "Courier New", monospace;
        font-size: 13px;
        font-weight: 700;
        color: {p['text_primary']};
        background: transparent;
    }}

    QLabel#LineContentText {{
        font-weight: 600;
        color: {p['text_primary']};
        background: transparent;
    }}

    /* Buttons */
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
        background-color: {p['bg_hover']};
        border-color: {p['border_hover']};
        color: {p['text_primary']};
    }}
    QPushButton:pressed {{
        background-color: {p['bg_pressed']};
        color: {p['text_primary']};
    }}
    QPushButton:disabled {{
        background-color: {p['bg_input_disabled']};
        color: {p['text_disabled']};
        border-color: {p['border']};
    }}

    QPushButton#PrimaryButton {{
        background-color: {p['accent']};
        color: {p['on_accent']};
        border: 1px solid {p['accent']};
        border-radius: 8px;
        padding: 9px 18px;
        font-size: 13.5px;
        font-weight: 700;
    }}
    QPushButton#PrimaryButton:hover {{
        background-color: {p['accent_hover']};
        border-color: {p['accent_hover']};
        color: {p['on_accent']};
    }}
    QPushButton#PrimaryButton:pressed {{
        background-color: {p['accent_pressed']};
        border-color: {p['accent_pressed']};
        color: {p['on_accent']};
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: {p['bg_input_disabled']};
        border-color: {p['border']};
        color: {p['text_disabled']};
    }}

    QPushButton#DangerButton {{
        background-color: {p['danger_btn_bg']};
        color: {p['error_text']};
        border: 1px solid {p['danger_btn_border']};
        border-radius: 8px;
    }}
    QPushButton#DangerButton:hover {{
        background-color: {p['danger_btn_hover']};
        border-color: {p['error']};
    }}
    QPushButton#DangerButton:disabled {{
        background-color: {p['bg_input_disabled']};
        color: {p['text_disabled']};
        border-color: {p['border']};
    }}

    /* Inputs */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p['bg_input']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 6px 10px;
        color: {p['text_primary']};
        min-height: 22px;
        selection-background-color: {p['accent']};
        selection-color: {p['on_accent']};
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
        border-color: {p['border_hover']};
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
        background-color: {p['bg_input_disabled']};
        color: {p['text_disabled']};
        border-color: {p['border']};
    }}

    QLineEdit#MonoInput {{
        font-family: "Consolas", "Courier New", monospace;
        font-weight: 700;
        font-size: 13.5px;
    }}

    QLineEdit#BoldInput {{
        font-weight: 700;
        font-size: 13.5px;
    }}

    QLineEdit#SearchInput {{
        font-size: 14.5px;
        font-weight: 600;
        padding: 8px 12px;
    }}
    QLineEdit#SearchInput:focus {{
        padding: 7px 11px;
    }}

    QSpinBox#QuantityInput {{
        font-size: 17px;
        font-weight: 700;
        padding: 7px 34px 7px 12px;
    }}
    QSpinBox#QuantityInput:focus {{
        padding: 6px 33px 6px 11px;
    }}

    QComboBox::drop-down {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 30px;
        border: none;
        border-left: 1px solid {p['border']};
        border-top-right-radius: 7px;
        border-bottom-right-radius: 7px;
        background-color: {p['bg_subtle']};
        margin: 1px;
    }}
    QComboBox::drop-down:hover {{
        background-color: {p['bg_hover']};
    }}
    QComboBox::drop-down:pressed {{
        background-color: {p['bg_pressed']};
    }}
    QComboBox::drop-down:focus {{
        margin: 2px;
        border-top-right-radius: 6px;
        border-bottom-right-radius: 6px;
    }}
    QComboBox::drop-down:disabled {{
        background-color: {p['bg_input_disabled']};
        border-left-color: {p['border']};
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
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 4px;
        outline: 0;
        selection-background-color: {p['accent_soft']};
        selection-color: {p['accent_text']};
    }}
    QComboBox QAbstractItemView::item {{
        padding: 7px 10px;
        border-radius: 5px;
        min-height: 20px;
        color: {p['text_primary']};
    }}
    QComboBox QAbstractItemView::item:selected {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
    }}

    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 26px;
        border: none;
        border-left: 1px solid {p['border']};
        border-bottom: 1px solid {p['border']};
        border-top-right-radius: 7px;
        background-color: {p['bg_subtle']};
        margin-top: 1px;
        margin-right: 1px;
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 26px;
        border: none;
        border-left: 1px solid {p['border']};
        border-bottom-right-radius: 7px;
        background-color: {p['bg_subtle']};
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
        background-color: {p['bg_hover']};
    }}
    QSpinBox::up-button:pressed, QDoubleSpinBox::up-button:pressed,
    QSpinBox::down-button:pressed, QDoubleSpinBox::down-button:pressed {{
        background-color: {p['bg_pressed']};
    }}
    QSpinBox::up-button:disabled, QDoubleSpinBox::up-button:disabled,
    QSpinBox::down-button:disabled, QDoubleSpinBox::down-button:disabled {{
        background-color: {p['bg_input_disabled']};
        border-left-color: {p['border']};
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

    /* Tables */
    QTableWidget {{
        background-color: {p['bg_card']};
        alternate-background-color: {p['bg_subtle']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        gridline-color: {p['border']};
        color: {p['text_primary']};
        selection-background-color: {p['accent_soft']};
        selection-color: {p['text_primary']};
        outline: 0;
    }}
    QTableWidget::item {{
        padding: 6px 8px;
        color: {p['text_primary']};
    }}
    QTableWidget::item:selected {{
        background-color: {p['accent_soft']};
        color: {p['text_primary']};
    }}
    QHeaderView {{
        background-color: {p['bg_subtle']};
        border: none;
        border-bottom: 1px solid {p['border']};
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
        border-right: 1px solid {p['border']};
        border-bottom: 1px solid {p['border']};
    }}
    QTableCornerButton::section {{
        background-color: {p['bg_subtle']};
        border: none;
    }}

    /* Tabs */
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
        padding: 8px 14px;
        margin-right: 4px;
        font-weight: 600;
    }}
    QTabBar::tab:hover {{
        background-color: {p['bg_hover']};
        color: {p['text_primary']};
    }}
    QTabBar::tab:selected {{
        background-color: {p['bg_card']};
        color: {p['accent_text']};
        font-weight: 700;
        border-bottom: 2px solid {p['bg_card']};
    }}

    /* Scroll areas & scrollbars */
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
        background: {p['scrollbar']};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p['scrollbar_hover']};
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
        background: {p['scrollbar']};
        border-radius: 4px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: {p['scrollbar_hover']};
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: transparent;
        width: 0px;
    }}

    /* Checkboxes */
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
        border: 1.5px solid {p['border_hover']};
        background-color: {p['bg_input']};
    }}
    QCheckBox::indicator:hover {{
        border-color: {p['accent']};
    }}
    QCheckBox::indicator:checked {{
        border-color: {p['accent']};
        background-color: {p['accent']};
        image: url({check_mark});
    }}
    QCheckBox::indicator:checked:hover {{
        border-color: {p['accent_hover']};
        background-color: {p['accent_hover']};
    }}
    QCheckBox::indicator:disabled {{
        border-color: {p['border']};
        background-color: {p['bg_input_disabled']};
    }}
    QCheckBox:disabled {{
        color: {p['text_disabled']};
    }}

    /* Menus & Tooltips & Console */
    QMenu {{
        background-color: {p['bg_card']};
        color: {p['text_primary']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 7px 14px;
        border-radius: 6px;
        color: {p['text_primary']};
    }}
    QMenu::item:selected {{
        background-color: {p['accent_soft']};
        color: {p['accent_text']};
    }}

    QPlainTextEdit {{
        background-color: {p['bg_console']};
        color: {p['fg_console']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 10px;
        font-family: "Consolas", monospace;
        font-size: 12px;
    }}

    QToolTip {{
        background-color: {p['tooltip_bg']};
        color: {p['tooltip_text']};
        border: 1px solid {p['border']};
        padding: 6px 8px;
        border-radius: 6px;
        font-size: 12px;
    }}
    """
