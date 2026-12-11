"""End-to-end GUI acceptance test using pytest-qt."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt

from app.main_window import SmartLabelMainWindow
from app.state import SmartLabelController
from database.sqlite_db import SQLiteDatabase
from models.settings import DataSourceMode


def test_end_to_end_operator_workflow_in_gui(
    qtbot,
    temp_db: SQLiteDatabase,
    sample_workbook_path: Path,
) -> None:
    ctrl = SmartLabelController(db=temp_db)
    settings = ctrl.settings.model_copy(deep=True)
    settings.active_data_source = DataSourceMode.EXCEL
    settings.excel.workbook_path = str(sample_workbook_path)
    settings.excel.worksheet_name = "Products"
    settings.printer.simulate_if_no_printer = True
    settings.printer.confirm_before_print = False
    ctrl.save_settings(settings)

    win = SmartLabelMainWindow(controller=ctrl)
    qtbot.addWidget(win)
    dash = win._dashboard_view

    # Step 1 & 2: Enter Plan No. 01291 + Return
    dash._plan_input.setText("01291")
    qtbot.keyClick(dash._plan_input, Qt.Key.Key_Return)

    assert dash._product_name_field.text() == "Cotton Shirt"
    assert dash._sticker_code_field.text() == "01"
    assert "3 of 6" in dash._line_count_badge.text()
    assert ctrl.current_plan is not None
    assert ctrl.current_plan.header_height_mm == 16.0
    assert dash._print_btn.isEnabled()

    # Step 5: Quantity 10 updates Print button dynamically
    dash._qty_spin.setValue(10)
    assert dash._print_btn.text() == "PRINT 10 STICKERS"

    # Step 6: Click Print (simulation mode) -> recorded in Print History
    qtbot.mouseClick(dash._print_btn, Qt.MouseButton.LeftButton)
    rows = ctrl.history_service.query_history()
    assert len(rows) == 1
    assert rows[0].plan_no == "01291"
    assert rows[0].quantity == 10
    assert rows[0].status.value == "SUCCESS"

    # Missing Plan No. disables Print button and shows PRODUCT NOT FOUND
    dash._plan_input.setText("77777")
    qtbot.keyClick(dash._plan_input, Qt.Key.Key_Return)
    assert dash._product_name_field.text() == "PRODUCT NOT FOUND"
    assert not dash._print_btn.isEnabled()

    # Switching to Mock ERP Mode preserves identical workflow
    s2 = ctrl.settings.model_copy(deep=True)
    s2.active_data_source = DataSourceMode.MOCK_ERP
    ctrl.save_settings(s2)

    dash._plan_input.setText("01450")
    qtbot.keyClick(dash._plan_input, Qt.Key.Key_Return)
    assert dash._product_name_field.text() == "Denim Jeans"
    assert "6 of 6" in dash._line_count_badge.text()
