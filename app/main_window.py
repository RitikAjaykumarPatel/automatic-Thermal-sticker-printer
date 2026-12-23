"""SmartLabel Main Window with full-width top navigation bar, themes, and RBAC."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.animations import animate_theme_settle, transition_stacked_widget
from app.state import SmartLabelController
from app.theme import (
    apply_theme,
    get_active_theme_name,
    get_palette,
    resolve_effective_theme,
)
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
from models.settings import ThemeMode


class SmartLabelMainWindow(QMainWindow):
    """Desktop shell with top navigation bar, Light/Dark/Auto theming, and RBAC."""

    _NAV_ITEMS = [
        # (key, title, subtitle, admin_only, group)
        ("dashboard", "Print Stickers", "Search by Item No. or Product Name, verify the live preview, and print.", False, "OPERATOR"),
        ("history", "Print History", "Review completed, failed, and cancelled print jobs.", False, "OPERATOR"),
        ("data_source", "Excel & Data", "Manage the single Product Master worksheet, barcode column, and validation.", True, "ADMINISTRATION"),
        ("designer", "Sticker Designer", "Adjust Zone 1 Header, Zone 2 Body, and Zone 3 Barcode layout.", True, "ADMINISTRATION"),
        ("barcode", "Barcode Settings", "Configure barcode symbology, rotation defaults/overrides, and scan validation.", True, "ADMINISTRATION"),
        ("printer", "Printer Settings", "Select Windows thermal label printer driver, print quality, and diagnostics.", True, "ADMINISTRATION"),
        ("settings", "App & Security", "Appearance theme, workflow policy, administrator password, and audit logs.", True, "ADMINISTRATION"),
    ]

    def __init__(self, controller: Optional[SmartLabelController] = None) -> None:
        super().__init__()
        self._ctrl = controller or SmartLabelController()
        self.setWindowTitle(f"{APP_NAME} — {APP_SUBTITLE} (v{APP_VERSION})")
        custom_icon = (
            Path(self._ctrl.settings.shortcut_icon_path)
            if self._ctrl.settings.shortcut_icon_path
            else None
        )
        icon_path = custom_icon if (custom_icon and custom_icon.is_file()) else get_app_icon_path()
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.resize(1360, 840)
        self.setMinimumSize(900, 680)

        self._nav_buttons: dict[str, QPushButton] = {}
        self._current_index: int = 0
        self._last_effective_theme: str = get_active_theme_name()

        app = QApplication.instance()
        if isinstance(app, QApplication):
            self._last_effective_theme = apply_theme(app, mode=self._ctrl.settings.theme_mode)
            try:
                app.styleHints().colorSchemeChanged.connect(self._on_system_theme_changed)
            except AttributeError:
                pass

        self._build_ui()
        self._bind_signals()
        self._update_role_ui()
        self._update_theme_button_ui()

        # Poll Windows registry appearance lightly so Auto mode tracks live OS changes reliably
        self._sys_theme_timer = QTimer(self)
        self._sys_theme_timer.setInterval(2500)
        self._sys_theme_timer.timeout.connect(self._check_system_theme_poll)
        self._sys_theme_timer.start()

        if self._ctrl.settings.auto_focus_search_input:
            self._dashboard_view.focus_search_input()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # FULL-WIDTH TOP NAVIGATION BAR
        top_nav = QFrame()
        top_nav.setObjectName("TopNavBar")
        top_nav.setFixedHeight(68)
        top_nav_layout = QHBoxLayout(top_nav)
        top_nav_layout.setContentsMargins(0, 0, 0, 0)
        top_nav_layout.setSpacing(0)

        self._nav_scroll_area = QScrollArea()
        self._nav_scroll_area.setObjectName("NavigationScrollArea")
        self._nav_scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._nav_scroll_area.setWidgetResizable(True)
        self._nav_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._nav_scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._nav_scroll_area.setToolTip("Scroll horizontally to view all navigation options")
        self._nav_scroll_area.horizontalScrollBar().setObjectName(
            "NavigationHorizontalScrollBar"
        )
        self._nav_scroll_area.horizontalScrollBar().setFixedHeight(12)
        self._nav_scroll_area.horizontalScrollBar().setToolTip(
            "Drag to view more navigation options"
        )
        nav_contents = QWidget()
        nav_layout = QHBoxLayout(nav_contents)
        nav_layout.setContentsMargins(16, 4, 16, 4)
        nav_layout.setSpacing(8)
        top_nav_layout.addWidget(self._nav_scroll_area)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)

        # Operator menu options
        op_row = QHBoxLayout()
        op_row.setSpacing(4)
        for idx, (key, title, _, admin_only, group) in enumerate(self._NAV_ITEMS):
            if group != "OPERATOR":
                continue
            btn = self._create_nav_button(idx, key, title, admin_only)
            op_row.addWidget(btn)
        nav_layout.addLayout(op_row)

        # Subtle vertical divider
        sep = QFrame()
        sep.setObjectName("NavDivider")
        sep.setFixedWidth(1)
        sep.setFixedHeight(26)
        nav_layout.addWidget(sep)

        # Grouped ADMINISTRATION heading + single lock/unlock icon + admin menu options
        admin_frame = QFrame()
        admin_frame.setObjectName("AdminNavGroup")
        admin_layout = QHBoxLayout(admin_frame)
        admin_layout.setContentsMargins(10, 3, 5, 3)
        admin_layout.setSpacing(3)

        admin_lbl = QLabel("ADMINISTRATION")
        admin_lbl.setObjectName("AdminGroupLabel")
        admin_layout.addWidget(admin_lbl)

        self._admin_lock_icon_btn = QPushButton()
        self._admin_lock_icon_btn.setObjectName("AdminHeadingLockButton")
        self._admin_lock_icon_btn.setFixedSize(26, 26)
        self._admin_lock_icon_btn.setIconSize(QSize(15, 15))
        self._admin_lock_icon_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._admin_lock_icon_btn.clicked.connect(self._on_admin_lock_clicked)
        admin_layout.addWidget(self._admin_lock_icon_btn)

        admin_sep = QFrame()
        admin_sep.setObjectName("NavDivider")
        admin_sep.setFixedWidth(1)
        admin_sep.setFixedHeight(20)
        admin_layout.addSpacing(2)
        admin_layout.addWidget(admin_sep)
        admin_layout.addSpacing(2)

        for idx, (key, title, _, admin_only, group) in enumerate(self._NAV_ITEMS):
            if group != "ADMINISTRATION":
                continue
            btn = self._create_nav_button(idx, key, title, admin_only)
            admin_layout.addWidget(btn)
        nav_layout.addWidget(admin_frame)

        nav_layout.addStretch(1)

        # Admin auto-lock countdown pill (visible only when unlocked)
        self._hdr_lock_badge = StatusBadge("", "warning")
        self._hdr_lock_badge.setVisible(False)
        nav_layout.addWidget(self._hdr_lock_badge)

        # Theme selector button (Light / Dark / Auto menu)
        self._theme_btn = QPushButton("Auto")
        self._theme_btn.setObjectName("ThemeToggleButton")
        self._theme_btn.setIconSize(QSize(15, 15))
        self._theme_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._theme_btn.setToolTip("Switch application theme (Light / Dark / Auto)")
        self._theme_menu = QMenu(self._theme_btn)
        self._theme_actions = {}
        for mode, label in (
            (ThemeMode.LIGHT, "Light  (Blue accents)"),
            (ThemeMode.DARK, "Dark  (Yellow accents)"),
            (ThemeMode.AUTO, "Auto  (Follow Windows)"),
        ):
            act = self._theme_menu.addAction(label)
            act.setCheckable(True)
            act.triggered.connect(lambda checked=False, m=mode: self._ctrl.set_theme_mode(m))
            self._theme_actions[mode] = act
        self._theme_btn.setMenu(self._theme_menu)
        nav_layout.addWidget(self._theme_btn)

        nav_contents.setMinimumWidth(nav_layout.sizeHint().width())
        self._nav_scroll_area.setWidget(nav_contents)

        root.addWidget(top_nav)

        # Optional compact page header (shown on non-Dashboard views only so Print Stickers
        # uses the full 50/50 two-column layout directly beneath the top navigation bar)
        self._sub_header = QFrame()
        self._sub_header.setObjectName("TopNavBar")
        sh = QHBoxLayout(self._sub_header)
        sh.setContentsMargins(20, 10, 20, 10)
        sh.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        self._page_title = QLabel(self._NAV_ITEMS[0][1])
        self._page_title.setObjectName("PageTitle")
        self._page_subtitle = QLabel(self._NAV_ITEMS[0][2])
        self._page_subtitle.setObjectName("PageSubtitle")
        title_col.addWidget(self._page_title)
        title_col.addWidget(self._page_subtitle)
        sh.addLayout(title_col)
        sh.addStretch(1)
        self._sub_header.setVisible(False)
        root.addWidget(self._sub_header)

        # MAIN CONTENT STACK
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

        root.addWidget(self._stack, stretch=1)
        self._nav_buttons["dashboard"].setChecked(True)

    def _create_nav_button(self, idx: int, key: str, title: str, admin_only: bool) -> QPushButton:
        btn = QPushButton(title.replace("&", "&&"))
        btn.setObjectName("TopNavButton")
        btn.setCheckable(True)
        btn.setMinimumWidth(btn.sizeHint().width() + 8)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setProperty("admin_only", admin_only)
        btn.setProperty("base_title", title)
        btn.clicked.connect(lambda checked=False, i=idx, k=key: self._on_nav_clicked(i, k))
        self._nav_group.addButton(btn, idx)
        self._nav_buttons[key] = btn
        return btn

    def _bind_signals(self) -> None:
        self._ctrl.role_changed.connect(self._on_role_changed)
        self._ctrl.lock_countdown_updated.connect(self._on_countdown_tick)
        self._ctrl.theme_changed.connect(self._on_theme_mode_changed)

    def _on_theme_mode_changed(self, _mode_val: str) -> None:
        self._apply_current_theme(animate=True)

    def _on_system_theme_changed(self, _scheme: object = None) -> None:
        if self._ctrl.settings.theme_mode == ThemeMode.AUTO:
            self._apply_current_theme(animate=True)

    def _check_system_theme_poll(self) -> None:
        if self._ctrl.settings.theme_mode != ThemeMode.AUTO:
            return
        resolved = resolve_effective_theme(ThemeMode.AUTO)
        if resolved != self._last_effective_theme:
            self._apply_current_theme(animate=True)

    def _apply_current_theme(self, animate: bool = False) -> None:
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            return
        mode = self._ctrl.settings.theme_mode
        new_effective = apply_theme(app, mode=mode)
        changed_visual = new_effective != self._last_effective_theme
        self._last_effective_theme = new_effective

        # Refresh theme-aware dynamic badges and icons across all views
        for badge in self.findChildren(StatusBadge):
            badge.refresh_theme()
        self._update_role_ui()
        self._update_theme_button_ui()

        for view in (
            self._dashboard_view,
            self._history_view,
            self._data_source_view,
            self._designer_view,
            self._barcode_view,
            self._printer_view,
            self._app_settings_view,
        ):
            refresh_fn = getattr(view, "refresh_theme_styles", None)
            if callable(refresh_fn):
                refresh_fn()

        if animate and changed_visual and self.isVisible():
            animate_theme_settle(self.centralWidget(), duration_ms=140)

    def _update_theme_button_ui(self) -> None:
        mode = self._ctrl.settings.theme_mode
        p = get_palette()
        icon_map = {
            ThemeMode.LIGHT: ("sun", "Light"),
            ThemeMode.DARK: ("moon", "Dark"),
            ThemeMode.AUTO: ("auto", "Auto"),
        }
        icon_kind, label = icon_map.get(mode, ("auto", "Auto"))
        self._theme_btn.setText(label)
        self._theme_btn.setIcon(make_nav_icon(icon_kind, p["text_secondary"], size=15))
        for m, act in self._theme_actions.items():
            act.setChecked(m == mode)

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
            self._ctrl.audit_service.record(action="Admin Unlocked", details=reason or "Navigation access")
            self._ctrl.audit_updated.emit()
            self._ctrl.role_changed.emit(UserRole.ADMIN.value)
            return True
        return False

    def _on_admin_lock_clicked(self) -> None:
        if self._ctrl.auth_service.is_admin:
            if self._current_index == 3 and not self._designer_view.confirm_discard_if_dirty():
                return
            self._ctrl.lock_admin()
        else:
            self._ensure_admin_authenticated("Unlock Administration Area")

    def _on_nav_clicked(self, index: int, key: str) -> None:
        _, title, subtitle, admin_only, _ = self._NAV_ITEMS[index]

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
        self._sub_header.setVisible(key != "dashboard")
        self._page_title.setText(title)
        self._page_subtitle.setText(subtitle)
        self._nav_buttons[key].setChecked(True)
        transition_stacked_widget(self._stack, index, duration_ms=140)
        if key == "dashboard":
            self._dashboard_view.focus_search_input()
        elif key == "history":
            self._history_view.refresh_table()
        elif key == "settings":
            self._app_settings_view.refresh_audit_log()

    def _on_role_changed(self, _role: str) -> None:
        self._update_role_ui()
        current_admin_only = self._NAV_ITEMS[self._current_index][3]
        if current_admin_only and not self._ctrl.auth_service.is_admin:
            item = self._NAV_ITEMS[0]
            self._switch_page(0, item[0], item[1], item[2])

    def _on_countdown_tick(self, remaining_sec: int) -> None:
        if self._ctrl.auth_service.is_admin and remaining_sec > 0:
            mins, secs = divmod(remaining_sec, 60)
            self._hdr_lock_badge.set_status(f"{mins}:{secs:02d}", "warning")
            self._hdr_lock_badge.setToolTip(f"Admin area auto-locks in {mins}m {secs:02d}s")
            self._hdr_lock_badge.setVisible(True)
        else:
            self._hdr_lock_badge.setVisible(False)

    def _update_role_ui(self) -> None:
        is_admin = self._ctrl.auth_service.is_admin
        p = get_palette()
        if is_admin:
            self._admin_lock_icon_btn.setIcon(make_nav_icon("unlock", p["success"], size=15))
            self._admin_lock_icon_btn.setToolTip("Administration unlocked — click to lock")
            self._admin_lock_icon_btn.setAccessibleName("Lock Administration")
            rem = self._ctrl.auth_service.remaining_lock_seconds()
            self._on_countdown_tick(rem)
        else:
            self._admin_lock_icon_btn.setIcon(make_nav_icon("lock", p["text_secondary"], size=15))
            self._admin_lock_icon_btn.setToolTip("Administration locked — click to unlock")
            self._admin_lock_icon_btn.setAccessibleName("Unlock Administration")
            self._hdr_lock_badge.setVisible(False)

    def open_dashboard_for_reprint(self, item_no: str, quantity: int) -> None:
        item = self._NAV_ITEMS[0]
        self._switch_page(0, item[0], item[1], item[2])
        self._dashboard_view.load_item_from_external(item_no, quantity)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._designer_view.is_dirty and not self._designer_view.confirm_discard_if_dirty():
            event.ignore()
            return
        super().closeEvent(event)
