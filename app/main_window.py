"""SmartLabel Main Window with Operator/Administration sidebar and RBAC lock."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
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
from app.theme import apply_theme, build_stylesheet
from app.views import (
    AppSettingsView,
    BarcodeSettingsView,
    DashboardView,
    DataSourceView,
    PrintHistoryView,
    PrinterSettingsView,
    StickerDesignerView,
)
from app.widgets.auth_dialogs import AdminLoginDialog, AdminSetupDialog
from app.widgets.icon_factory import make_nav_icon
from app.widgets.status_badge import StatusBadge
from config.constants import APP_NAME, APP_SUBTITLE, APP_VERSION, get_app_icon_path
from models.auth import UserRole


class SmartLabelMainWindow(QMainWindow):
    """Desktop shell enforcing role-based navigation and unsaved-changes warnings."""

    _NAV_ITEMS = [
        # (key, title, icon, subtitle, admin_only, group)
        ("dashboard", "Print Stickers", "print", "Enter Item No. or Product Name, verify the sticker preview, and print.", False, "OPERATOR"),
        ("history", "Print History", "history", "Review completed, failed, and cancelled print jobs.", False, "OPERATOR"),
        ("data_source", "Excel & Data", "excel", "Manage Product Master & Barcode Master workbook and validation.", True, "ADMINISTRATION"),
        ("designer", "Sticker Designer", "designer", "Adjust Zone 1 Header, Zone 2 Body, and Zone 3 Barcode layout.", True, "ADMINISTRATION"),
        ("barcode", "Barcode Settings", "barcode", "Configure barcode symbology, rotation, quiet zone, and scan validation.", True, "ADMINISTRATION"),
        ("printer", "Printer Settings", "printer", "Select thermal label printer, adjust print quality, and run test prints.", True, "ADMINISTRATION"),
        ("settings", "App & Security", "shield", "Workflow preferences, administrator password, and audit logs.", True, "ADMINISTRATION"),
    ]

    def __init__(self, controller: Optional[SmartLabelController] = None) -> None:
        super().__init__()
        self._ctrl = controller or SmartLabelController()
        self.setWindowTitle(f"{APP_NAME} — {APP_SUBTITLE}")
        custom_icon = Path(self._ctrl.settings.shortcut_icon_path) if self._ctrl.settings.shortcut_icon_path else None
        icon_path = custom_icon if (custom_icon and custom_icon.is_file()) else get_app_icon_path()
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.resize(1360, 860)
        self.setMinimumSize(1080, 700)
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app)
        self.setStyleSheet(build_stylesheet())

        self._nav_buttons: dict[str, QPushButton] = {}
        self._current_index: int = 0
        self._build_ui()

        self._ctrl.settings_changed.connect(self._update_header_badges)
        self._ctrl.role_changed.connect(self._on_role_changed)
        self._ctrl.lock_countdown_updated.connect(self._on_countdown_tick)
        self._update_header_badges()
        self._update_role_ui()

        if self._ctrl.settings.auto_focus_search_input:
            self._dashboard_view.focus_search_input()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # LEFT SIDEBAR
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(240)
        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(14, 18, 14, 16)
        sb.setSpacing(4)

        # Brand badge + title
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel("SL")
        logo.setFixedSize(36, 36)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet(
            "background-color: #0037B0; color: #FFFFFF; font-weight: 800; "
            "font-size: 14px; border-radius: 9px;"
        )
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand_title = QLabel(APP_NAME)
        brand_title.setStyleSheet("font-size: 17px; font-weight: 800; color: #1A1B23; background: transparent;")
        self._brand_sub = QLabel("Sticker Printing")
        self._brand_sub.setObjectName("PageSubtitle")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(self._brand_sub)
        brand_row.addWidget(logo)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        sb.addLayout(brand_row)
        sb.addSpacing(10)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #E2E8F0;")
        sb.addWidget(divider)
        sb.addSpacing(6)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        self._stack = QStackedWidget()
        self._dashboard_view = DashboardView(self._ctrl)
        self._history_view = PrintHistoryView(self._ctrl)
        self._data_source_view = DataSourceView(self._ctrl)
        self._designer_view = StickerDesignerView(self._ctrl)
        self._barcode_view = BarcodeSettingsView(self._ctrl)
        self._printer_view = PrinterSettingsView(self._ctrl)
        self._app_settings_view = AppSettingsView(self._ctrl)

        for v in (
            self._dashboard_view,
            self._history_view,
            self._data_source_view,
            self._designer_view,
            self._barcode_view,
            self._printer_view,
            self._app_settings_view,
        ):
            self._stack.addWidget(v)

        last_group = ""
        self._admin_lock_icon_btn: Optional[QPushButton] = None
        for idx, (key, title, icon_kind, _, admin_only, group) in enumerate(self._NAV_ITEMS):
            if group != last_group:
                if last_group:
                    sb.addSpacing(8)
                if group == "ADMINISTRATION":
                    hdr_row = QHBoxLayout()
                    hdr_row.setContentsMargins(0, 0, 4, 0)
                    hdr_row.setSpacing(4)
                    g_lbl = QLabel(group)
                    g_lbl.setObjectName("NavGroupHeader")
                    hdr_row.addWidget(g_lbl)
                    hdr_row.addStretch(1)

                    self._admin_lock_icon_btn = QPushButton()
                    self._admin_lock_icon_btn.setObjectName("AdminHeadingLockButton")
                    self._admin_lock_icon_btn.setFixedSize(26, 26)
                    self._admin_lock_icon_btn.setIconSize(QSize(16, 16))
                    self._admin_lock_icon_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                    self._admin_lock_icon_btn.clicked.connect(self._on_admin_button_clicked)
                    hdr_row.addWidget(self._admin_lock_icon_btn)
                    sb.addLayout(hdr_row)
                else:
                    g_lbl = QLabel(group)
                    g_lbl.setObjectName("NavGroupHeader")
                    sb.addWidget(g_lbl)
                last_group = group

            btn = QPushButton(f"  {title.replace('&', '&&')}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setIcon(make_nav_icon(icon_kind))
            btn.setIconSize(QSize(18, 18))
            btn.setProperty("admin_only", admin_only)
            btn.setProperty("base_title", title)
            btn.clicked.connect(lambda checked=False, i=idx, k=key: self._on_nav_clicked(i, k))
            self._nav_group.addButton(btn, idx)
            self._nav_buttons[key] = btn
            sb.addWidget(btn)

        sb.addStretch(1)

        self._admin_action_btn = QPushButton("  Admin Login")
        self._admin_action_btn.setObjectName("AdminLoginButton")
        self._admin_action_btn.setIcon(make_nav_icon("lock"))
        self._admin_action_btn.clicked.connect(self._on_admin_button_clicked)
        sb.addWidget(self._admin_action_btn)

        footer_lbl = QLabel(f"100 × 60 mm • v{APP_VERSION}")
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
        tb.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self._page_title = QLabel(self._NAV_ITEMS[0][1])
        self._page_title.setObjectName("PageTitle")
        self._page_subtitle = QLabel(self._NAV_ITEMS[0][3])
        self._page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self._page_title)
        title_col.addWidget(self._page_subtitle)
        tb.addLayout(title_col)
        tb.addStretch(1)

        self._hdr_lock_badge = StatusBadge("", "warning")
        self._hdr_lock_badge.setVisible(False)
        self._hdr_excel_badge = StatusBadge("Excel", "neutral")
        self._hdr_printer_badge = StatusBadge("Printer", "neutral")
        tb.addWidget(self._hdr_lock_badge)
        tb.addWidget(self._hdr_excel_badge)
        tb.addWidget(self._hdr_printer_badge)

        right_col.addWidget(top_bar)
        right_col.addWidget(self._stack, stretch=1)
        shell.addLayout(right_col, stretch=1)

        self._nav_buttons["dashboard"].setChecked(True)

    def _ensure_admin_authenticated(self, reason: str = "") -> bool:
        if self._ctrl.auth_service.is_admin:
            self._ctrl.touch_admin_activity()
            return True
        if not self._ctrl.auth_service.is_admin_configured():
            dlg = AdminSetupDialog(self._ctrl.auth_service, parent=self)
            if dlg.exec():
                self._ctrl.notify_admin_setup_completed()
                return True
            return False
        dlg = AdminLoginDialog(self._ctrl.auth_service, reason=reason, parent=self)
        if dlg.exec():
            self._ctrl.audit_service.record(action="Admin Unlocked", details=reason or "Sidebar access")
            self._ctrl.audit_updated.emit()
            self._ctrl.role_changed.emit(UserRole.ADMIN.value)
            return True
        return False

    def _on_admin_button_clicked(self) -> None:
        if self._ctrl.auth_service.is_admin:
            if self._current_index == 3 and not self._designer_view.confirm_discard_if_dirty():
                return
            self._ctrl.lock_admin()
        else:
            self._ensure_admin_authenticated("Unlock Administration Area")

    def _on_nav_clicked(self, index: int, key: str) -> None:
        _, title, _, subtitle, admin_only, _ = self._NAV_ITEMS[index]

        # Check unsaved changes if leaving Sticker Designer
        if self._current_index == 3 and index != 3:
            if not self._designer_view.confirm_discard_if_dirty():
                self._nav_buttons["designer"].setChecked(True)
                return

        if key == "history" and not self._ctrl.auth_service.is_admin:
            if not self._ctrl.settings.security.allow_operator_history:
                if not self._ensure_admin_authenticated("Print History is restricted to administrators."):
                    self._nav_buttons[self._NAV_ITEMS[self._current_index][0]].setChecked(True)
                    return

        if admin_only and not self._ensure_admin_authenticated(f"Administrator access required for {title}."):
            self._nav_buttons[self._NAV_ITEMS[self._current_index][0]].setChecked(True)
            return

        self._switch_page(index, key, title, subtitle)

    def _switch_page(self, index: int, key: str, title: str, subtitle: str) -> None:
        self._current_index = index
        self._stack.setCurrentIndex(index)
        self._page_title.setText(title)
        self._page_subtitle.setText(subtitle)
        self._nav_buttons[key].setChecked(True)
        if key == "dashboard":
            self._dashboard_view.focus_search_input()
        elif key == "history":
            self._history_view.refresh_table()
        elif key == "settings":
            self._app_settings_view.refresh_audit_log()

    def _on_role_changed(self, _role: str) -> None:
        self._update_role_ui()
        # If admin locked while viewing an admin-only screen, return cleanly to Print Stickers
        current_admin_only = self._NAV_ITEMS[self._current_index][4]
        if current_admin_only and not self._ctrl.auth_service.is_admin:
            item = self._NAV_ITEMS[0]
            self._switch_page(0, item[0], item[1], item[3])

    def _on_countdown_tick(self, remaining_sec: int) -> None:
        if self._ctrl.auth_service.is_admin and remaining_sec > 0:
            mins, secs = divmod(remaining_sec, 60)
            self._hdr_lock_badge.set_status(f"Auto-locks in {mins}m {secs:02d}s", "warning")
            self._hdr_lock_badge.setVisible(True)
        else:
            self._hdr_lock_badge.setVisible(False)

    def _update_role_ui(self) -> None:
        is_admin = self._ctrl.auth_service.is_admin
        self._brand_sub.setText("Admin Mode Active" if is_admin else "Sticker Printing")
        if is_admin:
            self._admin_action_btn.setObjectName("AdminLockButton")
            self._admin_action_btn.setText("  Lock Admin Area")
            self._admin_action_btn.setIcon(make_nav_icon("lock", "#BA1A1A"))
            rem = self._ctrl.auth_service.remaining_lock_seconds()
            self._on_countdown_tick(rem)
        else:
            self._admin_action_btn.setObjectName("AdminLoginButton")
            self._admin_action_btn.setText("  Admin Login")
            self._admin_action_btn.setIcon(make_nav_icon("lock", "#1A1B23"))
            self._hdr_lock_badge.setVisible(False)
        # Re-polish dynamic objectName style swap
        self._admin_action_btn.style().unpolish(self._admin_action_btn)
        self._admin_action_btn.style().polish(self._admin_action_btn)

        for _key, btn in self._nav_buttons.items():
            base = str(btn.property("base_title")).replace("&", "&&")
            btn.setText(f"  {base}")

        if self._admin_lock_icon_btn is not None:
            if is_admin:
                self._admin_lock_icon_btn.setIcon(make_nav_icon("unlock", "#15803D", size=16))
                self._admin_lock_icon_btn.setToolTip("Lock Administration")
                self._admin_lock_icon_btn.setAccessibleName("Lock Administration")
            else:
                self._admin_lock_icon_btn.setIcon(make_nav_icon("lock", "#334155", size=16))
                self._admin_lock_icon_btn.setToolTip("Unlock Administration")
                self._admin_lock_icon_btn.setAccessibleName("Unlock Administration")

    def _update_header_badges(self) -> None:
        if self._ctrl.excel_data_stale_or_failed:
            self._hdr_excel_badge.set_status("Excel Error", "error")
        elif (self._ctrl.settings.excel.workbook_path or "").strip():
            self._hdr_excel_badge.set_status("Excel Ready", "success")
        else:
            self._hdr_excel_badge.set_status("No Workbook", "warning")

        p_cfg = self._ctrl.settings.printer
        if p_cfg.printer_name:
            self._hdr_printer_badge.set_status(p_cfg.printer_name, "success")
        elif p_cfg.simulate_if_no_printer:
            self._hdr_printer_badge.set_status("Simulation Mode", "warning")
        else:
            self._hdr_printer_badge.set_status("No Printer", "warning")

    def open_dashboard_for_reprint(self, item_no: str, quantity: int) -> None:
        item = self._NAV_ITEMS[0]
        self._switch_page(0, item[0], item[1], item[3])
        self._dashboard_view.load_item_from_external(item_no, quantity)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._designer_view.is_dirty and not self._designer_view.confirm_discard_if_dirty():
            event.ignore()
            return
        super().closeEvent(event)
