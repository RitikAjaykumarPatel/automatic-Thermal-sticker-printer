"""End-to-end GUI acceptance tests using pytest-qt."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from app.main_window import SmartLabelMainWindow
from app.state import SmartLabelController
from app.views.data_source_view import DataSourceView
from database.sqlite_db import SQLiteDatabase
from models.exceptions import AuthorizationError


def _setup_controller(temp_db: SQLiteDatabase, sample_workbook_path: Path) -> SmartLabelController:
    ctrl = SmartLabelController(db=temp_db)
    ctrl.auth_service.setup_admin_password("AdminTest#2026")
    s = ctrl.settings.model_copy(deep=True)
    s.excel.workbook_path = str(sample_workbook_path)
    s.printer.simulate_if_no_printer = True
    s.printer.confirm_before_print = False
    ctrl.save_settings(s)
    ctrl.reload_excel_data()
    return ctrl


def test_end_to_end_operator_workflow_and_rbac(
    qtbot,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    ctrl = _setup_controller(temp_db, sample_workbook_path)
    # Lock back to Operator role for workflow verification
    ctrl.lock_admin()

    # Logic-layer RBAC blocks Operator from modifying protected settings
    with pytest.raises(AuthorizationError):
        ctrl.reload_excel_data()
    with pytest.raises(AuthorizationError):
        ctrl.save_settings(ctrl.settings)

    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)
    win.show()
    dash = win._dashboard_view  # noqa: SLF001

    # Search exact Item No. with leading zero
    dash._search_input.setText("01291")  # noqa: SLF001
    qtbot.keyClick(dash._search_input, Qt.Key.Key_Return)  # noqa: SLF001

    assert dash._item_no_field.text() == "01291"  # noqa: SLF001
    assert dash._product_name_field.text() == "Cotton Shirt"  # noqa: SLF001
    assert dash._barcode_no_field.text() == "8901234501290"  # noqa: SLF001
    assert "3 of 6" in dash._line_count_badge.text()  # noqa: SLF001
    assert ctrl.current_plan is not None
    assert ctrl.current_plan.barcode_zone is not None and ctrl.current_plan.barcode_zone.active
    assert dash._print_btn.isEnabled()  # noqa: SLF001

    # Dynamic quantity button label
    dash._qty_spin.setValue(10)  # noqa: SLF001
    assert dash._print_btn.text() == "PRINT 10 STICKERS"  # noqa: SLF001

    # Print in simulation mode -> recorded in history with Item No. + Barcode No.
    qtbot.mouseClick(dash._print_btn, Qt.MouseButton.LeftButton)  # noqa: SLF001
    rows = ctrl.history_service.query_history()
    assert len(rows) == 1
    assert rows[0].item_no == "01291"
    assert rows[0].barcode_no == "8901234501290"
    assert rows[0].quantity == 10
    assert rows[0].status.value == "SUCCESS"

    # Missing Item No. clears preview and disables Print
    dash._search_input.setText("77777")  # noqa: SLF001
    qtbot.keyClick(dash._search_input, Qt.Key.Key_Return)  # noqa: SLF001
    assert dash._product_name_field.text() == "PRODUCT NOT FOUND"  # noqa: SLF001
    assert not dash._print_btn.isEnabled()  # noqa: SLF001


def test_designer_dirty_state_cancel_and_save(
    qtbot,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    ctrl = _setup_controller(temp_db, sample_workbook_path)
    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)

    designer = win._designer_view  # noqa: SLF001
    assert not designer.is_dirty

    orig_h = ctrl.settings.layout.header_height_mm
    designer._hdr_height.setValue(20.0)  # noqa: SLF001
    assert designer.is_dirty
    assert ctrl.settings.layout.header_height_mm == orig_h  # not saved yet!

    # Cancel restores previous saved value
    designer._on_cancel()  # noqa: SLF001
    assert not designer.is_dirty
    assert designer._hdr_height.value() == orig_h  # noqa: SLF001


def test_excel_mapping_uses_one_barcode_column(qtbot, temp_db: SQLiteDatabase) -> None:
    view = DataSourceView(SmartLabelController(db=temp_db))
    qtbot.addWidget(view)

    assert "barcode_no" in view._prod_col_inputs  # noqa: SLF001
    assert not hasattr(view, "_bc_sheet_combo")
    assert not hasattr(view, "_bc_col_inputs")
    settings = view._collect_settings()  # noqa: SLF001
    assert settings.excel.product_column_mapping["barcode_no"] == "Barcode No."


def test_ui_refinements_workflow_strip_lock_icon_timeout_and_operator_printer(
    qtbot,
    monkeypatch,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    import json
    from PySide6.QtWidgets import QApplication, QMessageBox
    from config.settings import SettingsManager
    from models.settings import AppSettings

    # Legacy settings JSON containing removed default_quantity loads safely
    temp_db.set_setting(
        SettingsManager.SETTINGS_KEY,
        json.dumps({"default_quantity": 9, "warn_on_duplicate_item": False}),
    )
    migrated = SettingsManager(temp_db).load()
    assert not hasattr(migrated, "default_quantity")
    assert migrated.warn_on_duplicate_item is False

    ctrl = _setup_controller(temp_db, sample_workbook_path)
    ctrl.lock_admin()

    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)
    win.show()
    dash = win._dashboard_view  # noqa: SLF001
    settings_view = win._app_settings_view  # noqa: SLF001

    # 1. Workflow strip removed; operator quantity still works
    assert not hasattr(dash, "_step_pills")
    assert dash._qty_spin.value() == 1  # noqa: SLF001

    # 2. Default Print Quantity removed from App & Security
    assert not hasattr(settings_view, "_default_qty_spin")

    # 3. Single lock icon beside ADMINISTRATION heading, no [Lock] text on nav buttons
    for btn in win._nav_buttons.values():  # noqa: SLF001
        assert "[Lock]" not in btn.text()
        assert "[Unlock]" not in btn.text()

    lock_btn = win._admin_lock_icon_btn  # noqa: SLF001
    assert lock_btn is not None
    assert lock_btn.toolTip() == "Unlock Administration"

    # Unlock admin via controller -> icon tooltip updates
    assert ctrl.unlock_admin("AdminTest#2026")
    assert lock_btn.toolTip() == "Lock Administration"

    # 4. Separate numeric timeout input and validation
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **kw: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **kw: QMessageBox.StandardButton.Ok)
    settings_view._auto_lock_input.setText("0")  # noqa: SLF001
    settings_view._save_settings()  # noqa: SLF001
    assert ctrl.settings.security.auto_lock_minutes == 10  # default unchanged on invalid

    settings_view._auto_lock_input.setText("25")  # noqa: SLF001
    settings_view._save_settings()  # noqa: SLF001
    assert ctrl.settings.security.auto_lock_minutes == 25
    assert ctrl.auth_service._auto_lock_minutes == 25  # noqa: SLF001

    # 5. Operator printer selection works when locked and preserves Admin settings
    ctrl.lock_admin()
    orig_speed = ctrl.settings.printer.speed
    orig_darkness = ctrl.settings.printer.darkness
    ctrl.select_operator_printer("Unavailable Test Printer")
    assert ctrl.settings.printer.printer_name == "Unavailable Test Printer"
    assert ctrl.settings.printer.speed == orig_speed
    assert ctrl.settings.printer.darkness == orig_darkness
    assert dash._printer_status_msg.isVisible()  # noqa: SLF001
    assert "unavailable or disconnected" in dash._printer_status_msg.text().lower()  # noqa: SLF001

    # 6. Font family & resolutions 1366x768 and 1920x1080
    app = QApplication.instance()
    assert app is not None
    assert "Segoe UI" in app.font().family()

    for w, h in ((1366, 768), (1920, 1080)):
        win.resize(w, h)
        win.show()
        qtbot.wait(30)
        assert dash._search_btn.width() > 60 and dash._search_btn.height() >= 40  # noqa: SLF001
        assert dash._print_btn.width() > 100 and dash._print_btn.height() >= 48  # noqa: SLF001

    # 7. Verify PrimaryButton background actually renders dark blue (not white-on-white)
    search_img = dash._search_btn.grab().toImage()  # noqa: SLF001
    bg_px = search_img.pixelColor(4, 4)
    assert bg_px.red() < 40 and bg_px.blue() > 140


def test_navigation_scrolls_horizontally_when_width_is_constrained(
    qtbot,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    ctrl = _setup_controller(temp_db, sample_workbook_path)
    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)
    win.show()

    win._nav_scroll_area.setFixedWidth(500)  # noqa: SLF001
    qtbot.wait(30)

    scrollbar = win._nav_scroll_area.horizontalScrollBar()  # noqa: SLF001
    assert scrollbar.maximum() > 0
    scrollbar.setValue(scrollbar.maximum())
    assert scrollbar.value() == scrollbar.maximum()


def test_theme_transparent_labels_and_control_arrows(
    qtbot,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    from PySide6.QtWidgets import QFormLayout, QLabel

    ctrl = _setup_controller(temp_db, sample_workbook_path)
    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)
    win.show()
    qtbot.wait(30)

    # Switch to Barcode Settings and verify form labels render on pure white card background
    win._switch_page(4, "barcode", "Barcode Settings", "Test")  # noqa: SLF001
    qtbot.wait(30)
    bc_view = win._barcode_view  # noqa: SLF001
    form_labels = [
        lbl for lbl in bc_view.findChildren(QLabel)
        if lbl.text() == "Barcode Type:"
    ]
    assert form_labels
    lbl = form_labels[0]
    lbl_img = lbl.grab().toImage()
    assert lbl_img.pixelColor(1, 1).alpha() == 0

    card = lbl.parentWidget()
    assert card is not None
    card_img = card.grab().toImage()
    pos_in_card = lbl.mapTo(card, lbl.rect().topLeft())
    dpr_card = card_img.devicePixelRatio()
    bg_px = card_img.pixelColor(int((pos_in_card.x() + 1) * dpr_card), int((pos_in_card.y() + 1) * dpr_card))
    assert bg_px.red() == 255 and bg_px.green() == 255 and bg_px.blue() == 255

    # Verify QComboBox and QDoubleSpinBox render non-blank chevron arrows on the right
    cb_img = bc_view._format_combo.grab().toImage()  # noqa: SLF001
    dpr = cb_img.devicePixelRatio()
    x_start = int((bc_view._format_combo.width() - 26) * dpr)  # noqa: SLF001
    x_end = int((bc_view._format_combo.width() - 4) * dpr)  # noqa: SLF001
    dark_cb = sum(
        1
        for x in range(max(0, x_start), min(cb_img.width(), x_end))
        for y in range(int(6 * dpr), max(int(6 * dpr), cb_img.height() - int(6 * dpr)))
        if cb_img.pixelColor(x, y).lightness() < 150
    )
    assert dark_cb > 10

    sp_img = bc_view._zone_w.grab().toImage()  # noqa: SLF001
    sp_dpr = sp_img.devicePixelRatio()
    sx_start = int((bc_view._zone_w.width() - 24) * sp_dpr)  # noqa: SLF001
    sx_end = int((bc_view._zone_w.width() - 4) * sp_dpr)  # noqa: SLF001
    dark_sp = sum(
        1
        for x in range(max(0, sx_start), min(sp_img.width(), sx_end))
        for y in range(int(4 * sp_dpr), max(int(4 * sp_dpr), sp_img.height() - int(4 * sp_dpr)))
        if sp_img.pixelColor(x, y).lightness() < 150
    )
    assert dark_sp > 10

    # Verify Excel & Data save button escapes '&' so it does not render as '_R'
    assert "&&" in win._data_source_view._save_btn.text()  # noqa: SLF001


def test_dashboard_has_equal_columns_and_operator_mapping_reload(
    qtbot,
    monkeypatch,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    from openpyxl import load_workbook
    from PySide6.QtWidgets import QMessageBox

    ctrl = _setup_controller(temp_db, sample_workbook_path)
    ctrl.lock_admin()

    workbook = load_workbook(sample_workbook_path)
    workbook["Product Master"]["B2"] = "Updated Cotton Shirt"
    workbook.save(sample_workbook_path)
    workbook.close()

    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Ok,
    )
    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)
    win.resize(900, 680)
    win.show()
    qtbot.wait(30)

    dashboard = win._dashboard_view  # noqa: SLF001
    for width, height in ((900, 680), (1360, 840), (1920, 1080)):
        win.resize(width, height)
        qtbot.wait(30)
        assert abs(dashboard._left_scroll.width() - dashboard._right_panel.width()) <= 1  # noqa: SLF001

    dashboard._search_input.setText("01291")  # noqa: SLF001
    dashboard.perform_search()
    assert dashboard._product_name_field.text() == "Cotton Shirt"  # noqa: SLF001

    workbook_path = ctrl.settings.excel.workbook_path
    column_mapping = dict(ctrl.settings.excel.product_column_mapping)
    dashboard._reload_mapping_btn.click()  # noqa: SLF001

    assert dashboard._product_name_field.text() == "Updated Cotton Shirt"  # noqa: SLF001
    assert ctrl.settings.excel.workbook_path == workbook_path
    assert ctrl.settings.excel.product_column_mapping == column_mapping
    assert not ctrl.auth_service.is_admin
    with pytest.raises(AuthorizationError):
        ctrl.reload_excel_data()


def test_navigation_labels_remain_readable_at_minimum_window_width(
    qtbot,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    win = SmartLabelMainWindow(controller=_setup_controller(temp_db, sample_workbook_path))
    qtbot.addWidget(win)
    win.resize(win.minimumWidth(), win.height())
    win.show()
    qtbot.wait(30)

    scrollbar = win._nav_scroll_area.horizontalScrollBar()  # noqa: SLF001
    assert scrollbar.maximum() > 0
    for button in win._nav_buttons.values():  # noqa: SLF001
        assert button.width() >= button.sizeHint().width()

