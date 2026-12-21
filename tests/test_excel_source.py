"""Tests for two-worksheet ExcelDataSource (Product Master + Barcode Master)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import openpyxl
import pytest

from data_sources.excel_source import ExcelDataSource
from models.exceptions import ExcelReloadError
from models.layout import BarcodeFormat
from models.settings import ExcelConfig


def _build_two_sheet_wb(
    path: Path,
    products: list[list[object]],
    barcodes: list[list[object]],
    include_barcode_sheet: bool = True,
) -> Path:
    wb = openpyxl.Workbook()
    ws_p = wb.active
    ws_p.title = "Product Master"
    ws_p.append(["Item No.", "Product Name", "Line 1", "Line 2", "Line 3", "Line 4", "Line 5", "Line 6", "Barcode No."])
    for row in products:
        ws_p.append(row)
    if include_barcode_sheet:
        ws_b = wb.create_sheet("Barcode Master")
        ws_b.append(["Item No.", "Product Name", "Barcode No."])
        for row in barcodes:
            ws_b.append(row)
    wb.save(str(path))
    wb.close()
    return path


def test_exact_item_no_and_leading_zeros(sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)), barcode_format=BarcodeFormat.EAN13)
    report = src.reload_and_validate()
    assert report.ok
    assert report.barcode_sheet_found
    assert report.formula_rows_detected >= 9

    res = src.search("01291")
    assert res.found
    assert res.product is not None
    assert res.product.item_no == "01291"
    assert res.product.product_name == "Cotton Shirt"
    # Resolved authoritatively from Barcode Master even though openpyxl cannot evaluate formulas!
    assert res.product.barcode_no == "8901234501290"
    assert res.product.barcode_from_master
    assert res.product.barcode_status == "valid"
    assert res.product.product_master_has_formula

    # Missing leading zero must NOT match exact Item No.
    miss = src.search("1291")
    assert not miss.found

    # Numeric cell formatted as 00000 preserves leading zeros
    num_res = src.search("00009")
    assert num_res.found
    assert num_res.product is not None
    assert num_res.product.product_name == "Kids Hoodie"
    assert num_res.product.barcode_no == "8901234500095"


def test_partial_product_name_single_and_multiple_matches(sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    src.reload_and_validate()

    # Single partial match auto-selects product
    one = src.search("denim")
    assert one.found
    assert one.product is not None
    assert one.product.item_no == "01450"

    # Multiple partial matches return list with product=None for selection dialog
    many = src.search("shirt")
    assert many.found
    assert many.product is None
    assert len(many.matches) >= 3
    item_nos = {p.item_no for p in many.matches}
    assert {"01291", "01399", "01500"}.issubset(item_nos)


def test_empty_cells_skipped_and_order_preserved(sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    res = src.search("00540")
    assert res.found and res.product is not None
    assert res.product.header_line is not None
    assert res.product.header_line.text == "EXECUTIVE BLAZER"
    assert [(l.line_number, l.text) for l in res.product.body_lines] == [
        (3, "SIZE 40"),
        (5, "CHARCOAL"),
        (6, "DRY CLEAN ONLY"),
    ]


def test_missing_barcode_assignment_detected(sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    report = src.reload_and_validate()
    assert report.missing_barcode_count >= 1
    res = src.search("09999")
    assert res.found and res.product is not None
    assert res.product.barcode_no == ""
    assert res.product.barcode_status == "missing"
    assert any("No Barcode Master mapping" in w for w in res.warnings)


def test_validation_duplicates_mismatch_orphan_and_blank_name(tmp_path: Path) -> None:
    wb = _build_two_sheet_wb(
        tmp_path / "validation_cases.xlsx",
        products=[
            ["00100", "Alpha Shirt", "L1", "L2", None, None, None, None, "WRONG-CACHE"],
            ["00100", "Alpha Dup", "L1", None, None, None, None, None, ""],
            ["00200", "", "L1", None, None, None, None, None, ""],
            ["00300", "Gamma Pants", "L1", None, None, None, None, None, ""],
        ],
        barcodes=[
            ["00100", "Wrong Name", "123456789012"],
            ["00300", "Gamma Pants", "123456789012"],  # duplicate barcode!
            ["00999", "Orphan Item", "999999999999"],   # orphan in Barcode Master!
        ],
    )
    src = ExcelDataSource(ExcelConfig(workbook_path=str(wb), enforce_unique_barcodes=True))
    report = src.reload_and_validate()
    codes = {i.code for i in report.issues}
    assert "DUPLICATE_ITEM_PRODUCT_MASTER" in codes
    assert "DUPLICATE_BARCODE_NO" in codes
    assert "PRODUCT_NAME_MISMATCH" in codes
    assert "BARCODE_CACHE_MISMATCH" in codes
    assert "ORPHAN_BARCODE_ITEM" in codes
    assert "PRODUCT_BLANK_NAME" in codes


def test_source_workbook_never_modified(sample_workbook_path: Path) -> None:
    before_hash = hashlib.sha256(sample_workbook_path.read_bytes()).hexdigest()
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    src.reload_and_validate()
    src.search("01450")
    src.search("shirt")
    after_hash = hashlib.sha256(sample_workbook_path.read_bytes()).hexdigest()
    assert before_hash == after_hash


def test_reload_failure_clears_cache_no_stale_data(tmp_path: Path) -> None:
    wb = _build_two_sheet_wb(
        tmp_path / "temp_wb.xlsx",
        products=[["01001", "Widget", "HDR", "BODY", None, None, None, None, ""]],
        barcodes=[["01001", "Widget", "12345678"]],
    )
    src = ExcelDataSource(ExcelConfig(workbook_path=str(wb)))
    assert src.search("01001").found
    assert src.cache_valid

    wb.unlink()
    with pytest.raises(ExcelReloadError):
        src.reload_and_validate()
    assert not src.cache_valid
    assert src._cached_products is None  # noqa: SLF001


def test_shared_snapshot_fallback_when_workbook_locked(monkeypatch, sample_workbook_path: Path) -> None:
    src = ExcelDataSource(ExcelConfig(workbook_path=str(sample_workbook_path)))
    raw_bytes = sample_workbook_path.read_bytes()
    orig_read = Path.read_bytes

    def fake_read(self: Path) -> bytes:
        if self == sample_workbook_path:
            raise PermissionError("Simulated Excel lock")
        return orig_read(self)

    monkeypatch.setattr(Path, "read_bytes", fake_read)
    monkeypatch.setattr("data_sources.excel_source._read_bytes_win32_shared", lambda _p: raw_bytes)

    res = src.search("01291")
    assert res.found and res.product is not None
    assert res.product.barcode_no == "8901234501290"
