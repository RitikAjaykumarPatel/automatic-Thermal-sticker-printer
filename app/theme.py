"""Premium industrial SaaS light theme stylesheet for SmartLabel."""

from __future__ import annotations

PALETTE = {
    "bg_app": "#F4F6F9",
    "bg_sidebar": "#FFFFFF",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_input": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "accent": "#1D4ED8",
    "accent_hover": "#1E40AF",
    "accent_soft": "#EFF6FF",
    "success": "#15803D",
    "success_bg": "#DCFCE7",
    "warning": "#B45309",
    "warning_bg": "#FEF3C7",
    "error": "#DC2626",
    "error_bg": "#FEE2E2",
}


def build_stylesheet() -> str:
    """Return application-wide QSS stylesheet for clean industrial light theme."""
    p = PALETTE
    return f"""
    QMainWindow, QWidget {{
        background-color: {p['bg_app']};
        color: {p['text_primary']};
        font-family: "Segoe UI", "Arial", sans-serif;
        font-size: 13px;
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
        border-radius: 10px;
    }}

    QFrame#SubCard {{
        background-color: {p['bg_subtle']};
        border: 1px solid {p['border']};
        border-radius: 8px;
    }}

    QLabel#PageTitle {{
        font-size: 18px;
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
        font-size: 13px;
        font-weight: 700;
        color: {p['text_primary']};
        background: transparent;
    }}

    QLabel#FieldLabel {{
        font-size: 11px;
        font-weight: 600;
        color: {p['text_secondary']};
        background: transparent;
    }}

    QPushButton#NavButton {{
        text-align: left;
        padding: 10px 14px;
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: {p['text_secondary']};
        font-weight: 600;
        font-size: 13px;
    }}
    QPushButton#NavButton:hover {{
        background-color: {p['bg_subtle']};
        color: {p['text_primary']};
    }}
    QPushButton#NavButton:checked {{
        background-color: {p['accent_soft']};
        color: {p['accent']};
    }}

    QPushButton {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border_strong']};
        border-radius: 7px;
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
    }}
    QPushButton#DangerButton:hover {{
        background-color: #FEE2E2;
    }}

    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background-color: {p['bg_input']};
        border: 1px solid {p['border_strong']};
        border-radius: 7px;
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

    QLineEdit#PlanInput {{
        font-size: 17px;
        font-weight: 700;
        padding: 10px 12px;
        letter-spacing: 0.5px;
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

    QScrollArea {{
        border: none;
        background: transparent;
    }}

    QGroupBox {{
        font-weight: 700;
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        margin-top: 10px;
        padding-top: 14px;
        background-color: {p['bg_card']};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        background-color: {p['bg_card']};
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
        background-color: #0F172A;
        color: #FFFFFF;
        border: none;
        padding: 6px 8px;
        border-radius: 5px;
        font-size: 12px;
    }}
    """
