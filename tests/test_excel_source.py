"""Tests for ExcelDataSource lookup, leading zeros, empty lines, duplicates, and mapping."""

from __future__ import annotations

import hashlib
from pathlib import Path

import openpyxl

from data_sources.excel_source import ExcelDataSource
from models.exceptions import WorkbookLoadError
from models.settings import ExcelConfig


def test_exact_lookup_and_leading_zeros(sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path), worksheet_name="Products"))
    conn = src.test_connection()
    assert conn.ok

    res = src.lookup_plan("01291")
    assert res.found
    assert res.product is not None
    assert res.product.plan_no == "01291"
    assert res.product.product_name == "Cotton Shirt"
    assert res.product.sticker_code == "01"
    assert [l.text for l in res.product.populated_lines] == [
        "PREMIUM COTTON",
        "SIZE XL",
        "NAVY BLUE",
    ]

    # Exact match must NOT match without leading zero
    miss = src.lookup_plan("1291")
    assert not miss.found
    assert "PRODUCT NOT FOUND" in (miss.error_message or "")

    # Numeric cell formatted as 00000 preserves leading zeros
    num_res = src.lookup_plan("00009")
    assert num_res.found
    assert num_res.product is not None
    assert num_res.product.product_name == "Kids Hoodie"


def test_empty_cells_skipped_and_order_preserved(sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    res = src.lookup_plan("00540")
    assert res.found
    assert res.product is not None
    assert res.product.populated_count == 4
    assert [(l.line_number, l.text) for l in res.product.populated_lines] == [
        (1, "EXECUTIVE BLAZER"),
        (3, "SIZE 40"),
        (5, "CHARCOAL"),
        (6, "DRY CLEAN ONLY"),
    ]


def test_source_workbook_never_modified(sample_workbook_path: Path) -> None:
    before_hash = hashlib.sha256(sample_workbook_path.read_bytes()).hexdigest()
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    src.test_connection()
    src.lookup_plan("01450")
    src.scan_duplicate_plans()
    after_hash = hashlib.sha256(sample_workbook_path.read_bytes()).hexdigest()
    assert before_hash == after_hash


def test_duplicate_plan_detection(tmp_path: Path) -> None:
    wb_path = tmp_path / "dups.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append(["Plan No.", "Product Name", "Sticker Code", "Line 1", "Line 2", "Line 3", "Line 4", "Line 5", "Line 6"])
    ws.append(["01291", "Shirt A", "01", "LINE A", None, None, None, None, None])
    ws.append(["01291", "Shirt B", "02", "LINE B", None, None, None, None, None])
    wb.save(str(wb_path))
    wb.close()

    src = ExcelDataSource(ExcelConfig(workbook_path=str(wb_path)))
    dups = src.scan_duplicate_plans()
    assert dups == {"01291": [2, 3]}

    res = src.lookup_plan("01291")
    assert res.found
    assert res.duplicate_count == 2
    assert any("Duplicate Plan No." in w for w in res.warnings)


def test_custom_column_mapping(tmp_path: Path) -> None:
    wb_path = tmp_path / "custom_cols.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CustomSheet"
    ws.append(["Sticker Code", "PlanCode", "Item Title", "HeaderText", "Spec1", "Spec2", "Spec3", "Spec4", "Spec5"])
    ws.append(["02", "00421", "Custom Polo", "POLO SHIRT", "SIZE M", None, None, None, None])
    wb.save(str(wb_path))
    wb.close()

    cfg = ExcelConfig(
        workbook_path=str(wb_path),
        worksheet_name="CustomSheet",
        column_mapping={
            "plan_no": "PlanCode",
            "product_name": "Item Title",
            "sticker_code": "Sticker Code",
            "line_1": "HeaderText",
            "line_2": "Spec1",
            "line_3": "Spec2",
            "line_4": "Spec3",
            "line_5": "Spec4",
            "line_6": "Spec5",
        },
    )
    src = ExcelDataSource(cfg)
    res = src.lookup_plan("00421")
    assert res.found
    assert res.product is not None
    assert res.product.product_name == "Custom Polo"
    assert res.product.sticker_code == "02"
    assert [l.text for l in res.product.populated_lines] == ["POLO SHIRT", "SIZE M"]


def test_missing_workbook_raises_clear_error(tmp_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(tmp_path / "does_not_exist.xlsx")))
    conn = src.test_connection()
    assert not conn.ok
    try:
        src.lookup_plan("01291")
        assert False, "Expected WorkbookLoadError"
    except WorkbookLoadError as exc:
        assert "not found" in exc.user_message.lower()
