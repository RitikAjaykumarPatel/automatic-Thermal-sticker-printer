"""SmartLabel Main Window with clean sidebar navigation and 7 views."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.theme import build_stylesheet
from app.views import (
    AppSettingsView,
    ColourMasterView,
    DashboardView,
    DataSourceView,
    PrintHistoryView,
    PrinterSettingsView,
    StickerDesignerView,
)
from app.widgets.icon_factory import make_nav_icon
from app.widgets.status_badge import StatusBadge
from config.constants import APP_NAME, APP_SUBTITLE, APP_VERSION, get_app_icon_path


class SmartLabelMainWindow(QMainWindow):
    """Main desktop shell hosting navigation sidebar, header, and stacked views."""

    _NAV_ITEMS = [
        ("dashboard", "Dashboard", "dashboard", "Fast operator Plan No. lookup, preview, and printing"),
        ("data_source", "Data Source", "data", "Excel workbook selection and eCCOUNT ERP connection"),
        ("designer", "Sticker Designer", "designer", "Two-zone layout rules, overrides, and live guides"),
        ("colour_master", "Colour Master", "colours", "Sticker Code to Header Colour master mappings"),
        ("printer", "Printer Settings", "printer", "TSC printer selection, TSPL parameters, test & calibration"),
        ("history", "Print History", "history", "Audit trail, search, status filter, and confirmed reprint"),
        ("settings", "Application Settings", "settings", "Workflow preferences, mode switch, and diagnostic logs"),
    ]

    def __init__(self, controller: Optional[SmartLabelController] = None) -> None:
        super().__init__()
        self._ctrl = controller or SmartLabelController()
        self.setWindowTitle(f"{APP_NAME} — {APP_SUBTITLE}")
        icon_path = get_app_icon_path()
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1340, 840)
        self.setMinimumSize(1080, 700)
        self.setStyleSheet(build_stylesheet())

        self._nav_buttons: dict[str, QPushButton] = {}
        self._build_ui()
        self._ctrl.settings_changed.connect(self._update_header_badges)
        self._update_header_badges()

        if self._ctrl.settings.auto_focus_plan_input:
            self._dashboard_view.focus_plan_input()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # LEFT SIDEBAR
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(235)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 18, 14, 16)
        sb.setSpacing(6)

        brand_title = QLabel(APP_NAME)
        brand_title.setStyleSheet("font-size: 20px; font-weight: 800; color: #0F172A; background: transparent;")
        brand_sub = QLabel("Thermal Sticker Suite")
        brand_sub.setObjectName("PageSubtitle")
        sb.addWidget(brand_title)
        sb.addWidget(brand_sub)
        sb.addSpacing(14)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        self._stack = QStackedWidget()
        self._dashboard_view = DashboardView(self._ctrl)
        self._data_source_view = DataSourceView(self._ctrl)
        self._designer_view = StickerDesignerView(self._ctrl)
        self._colour_view = ColourMasterView(self._ctrl)
        self._printer_view = PrinterSettingsView(self._ctrl)
        self._history_view = PrintHistoryView(self._ctrl)
        self._app_settings_view = AppSettingsView(self._ctrl)

        views = [
            self._dashboard_view,
            self._data_source_view,
            self._designer_view,
            self._colour_view,
            self._printer_view,
            self._history_view,
            self._app_settings_view,
        ]
        for v in views:
            self._stack.addWidget(v)

        for idx, (key, title, icon_kind, _) in enumerate(self._NAV_ITEMS):
            btn = QPushButton(f"  {title}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setIcon(make_nav_icon(icon_kind))
            btn.setIconSize(QSize(18, 18))
            btn.clicked.connect(lambda checked=False, i=idx, k=key: self._switch_page(i, k))
            self._nav_group.addButton(btn, idx)
            self._nav_buttons[key] = btn
            sb.addWidget(btn)

        sb.addStretch(1)

        footer_lbl = QLabel(f"v{APP_VERSION} • 100×60 mm Landscape")
        footer_lbl.setObjectName("PageSubtitle")
        footer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sb.addWidget(footer_lbl)
        shell.addWidget(sidebar)

        # RIGHT CONTENT AREA
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopHeader")
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(22, 12, 22, 12)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._page_title = QLabel("Dashboard")
        self._page_title.setObjectName("PageTitle")
        self._page_subtitle = QLabel(self._NAV_ITEMS[0][3])
        self._page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self._page_title)
        title_col.addWidget(self._page_subtitle)
        tb.addLayout(title_col)
        tb.addStretch(1)

        self._hdr_source_badge = StatusBadge("Excel", "info")
        self._hdr_printer_badge = StatusBadge("Printer", "neutral")
        tb.addWidget(self._hdr_source_badge)
        tb.addWidget(self._hdr_printer_badge)

        right_col.addWidget(top_bar)
        right_col.addWidget(self._stack, stretch=1)
        shell.addLayout(right_col, stretch=1)

        self._nav_buttons["dashboard"].setChecked(True)

    def _switch_page(self, index: int, key: str) -> None:
        self._stack.setCurrentIndex(index)
        _, title, _, subtitle = self._NAV_ITEMS[index]
        self._page_title.setText(title)
        self._page_subtitle.setText(subtitle)
        if key == "dashboard":
            self._dashboard_view.focus_plan_input()
        elif key == "history":
            self._history_view.refresh_table()

    def _update_header_badges(self) -> None:
        self._hdr_source_badge.set_status(f"Source: {self._ctrl.data_source.source_name}", "info")
        p_cfg = self._ctrl.settings.printer
        if p_cfg.printer_name:
            self._hdr_printer_badge.set_status(f"Printer: {p_cfg.printer_name}", "success")
        elif p_cfg.simulate_if_no_printer:
            self._hdr_printer_badge.set_status("Printer: Simulation Mode", "warning")
        else:
            self._hdr_printer_badge.set_status("Printer: Not Selected", "warning")

    def open_dashboard_for_reprint(self, plan_no: str, quantity: int) -> None:
        self._nav_buttons["dashboard"].setChecked(True)
        self._switch_page(0, "dashboard")
        self._dashboard_view.load_plan_from_external(plan_no, quantity)
