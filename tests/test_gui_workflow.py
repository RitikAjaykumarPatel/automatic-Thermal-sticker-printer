"""End-to-end GUI acceptance tests using pytest-qt."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from app.main_window import SmartLabelMainWindow
from app.state import SmartLabelController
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
