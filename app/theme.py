"""SmartLabel Industrial light-mode design system stylesheet."""

from __future__ import annotations

PALETTE = {
    "bg_app": "#F4F6F9",
    "bg_sidebar": "#FFFFFF",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_inset": "#F1F5F9",
    "bg_input": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text_primary": "#1A1B23",
    "text_secondary": "#434655",
    "text_muted": "#64748B",
    "accent": "#0037B0",
    "accent_hover": "#1D4ED8",
    "accent_soft": "#E8EEFF",
    "success": "#15803D",
    "success_bg": "#DCFCE7",
    "success_text": "#14532D",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
    "warning_text": "#78350F",
    "error": "#BA1A1A",
    "error_bg": "#FFDAD6",
    "error_text": "#93000A",
}


def build_stylesheet() -> str:
    """Return application-wide QSS implementing the SmartLabel Industrial palette."""
    p = PALETTE
    return f"""
    QMainWindow, QWidget {{
        background-color: {p['bg_app']};
        color: {p['text_primary']};
        font-family: "Segoe UI", "Lato", "Arial", sans-serif;
        font-size: 13px;
    }}

    QDialog {{
        background-color: {p['bg_app']};
    }}

    QFrame#Sidebar {{
        background-color: {p['bg_sidebar']};
        border-right: 1px solid {p['border_strong']};
    }}

    QFrame#TopHeader {{
        background-color: {p['bg_card']};
        border-bottom: 1px solid {p['border']};
    }}

    QFrame#Card {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border_strong']};
        border-radius: 12px;
    }}

    QFrame#SubCard {{
        background-color: {p['bg_subtle']};
        border: 1px solid {p['border']};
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
    }}
    QPushButton:hover {{
        background-color: {p['bg_subtle']};
        border-color: #94A3B8;
    }}
    QPushButton:disabled {{
        background-color: #F1F5F9;
        color: #94A3B8;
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
    }}
    QPushButton#PrimaryButton:disabled {{
        background-color: #CBD5E1;
        border-color: #CBD5E1;
        color: #F8FAFC;
    }}

    QPushButton#DangerButton {{
        background-color: #FEF2F2;
        color: {p['error']};
        border: 1px solid #FECACA;
        border-radius: 8px;
    }}
    QPushButton#DangerButton:hover {{
        background-color: #FEE2E2;
    }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p['bg_input']};
        border: 1px solid {p['border_strong']};
        border-radius: 8px;
        padding: 7px 10px;
        color: {p['text_primary']};
        min-height: 20px;
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border: 1.5px solid {p['accent']};
    }}
    QLineEdit:read-only {{
        background-color: {p['bg_subtle']};
        color: {p['text_primary']};
    }}

    QLineEdit#SearchInput {{
        font-size: 16px;
        font-weight: 600;
        padding: 10px 12px;
    }}

    QSpinBox#QuantityInput {{
        font-size: 18px;
        font-weight: 700;
        padding: 8px 12px;
    }}

    QTableWidget {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        gridline-color: #F1F5F9;
        selection-background-color: {p['accent_soft']};
        selection-color: {p['text_primary']};
    }}
    QHeaderView::section {{
        background-color: {p['bg_subtle']};
        color: {p['text_secondary']};
        font-weight: 700;
        font-size: 11px;
        text-transform: uppercase;
        padding: 8px;
        border: none;
        border-bottom: 1px solid {p['border']};
    }}

    QTabWidget::pane {{
        border: 1px solid {p['border_strong']};
        border-radius: 10px;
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
    QTabBar::tab:selected {{
        background-color: {p['bg_card']};
        color: {p['accent']};
        font-weight: 700;
    }}

    QScrollArea {{
        border: none;
        background: transparent;
    }}

    QCheckBox {{
        spacing: 8px;
        font-weight: 500;
        color: {p['text_primary']};
        background: transparent;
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
