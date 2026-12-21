"""Read-only two-worksheet Excel data source (Product Master + Barcode Master)."""

from __future__ import annotations

import ctypes
import io
import logging
import os
import re
import time
from ctypes import wintypes
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional
from zipfile import BadZipFile

import openpyxl
from openpyxl.cell.cell import Cell
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.utils.exceptions import InvalidFileException

from config.constants import (
    BARCODE_LOGICAL_FIELDS,
    DEFAULT_BARCODE_HEADERS,
    DEFAULT_BARCODE_SHEET,
    DEFAULT_PRODUCT_HEADERS,
    DEFAULT_PRODUCT_SHEET,
    PRODUCT_LOGICAL_FIELDS,
)
from data_sources.base import BaseDataSource, ConnectionTestResult
from models.exceptions import ExcelReloadError, WorkbookLoadError, WorkbookLockedError
from models.layout import BarcodeFormat, TextAlignment
from models.product import (
    ExcelValidationReport,
    LookupResult,
    ProductRecord,
    StickerLine,
    ValidationIssue,
    ValidationSeverity,
)
from models.settings import ExcelConfig
from services.barcode_service import validate_barcode_data

logger = logging.getLogger("smartlabel.excel")

_ZERO_PAD_RE = re.compile(r"^0+$")
_EXCEL_ERR_LITERALS = {"#N/A", "#NAME?", "#REF!", "#VALUE!", "#DIV/0!", "#NUM!", "#NULL!"}


def _normalize_header(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _normalize_name(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _read_bytes_win32_shared(path: Path) -> bytes:
    """Read file bytes on Windows with full share flags so open Excel sheets stay readable."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create_file = kernel32.CreateFileW
    create_file.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    create_file.restype = wintypes.HANDLE

    read_file = kernel32.ReadFile
    read_file.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.c_void_p,
    ]
    read_file.restype = wintypes.BOOL

    close_handle = kernel32.CloseHandle
    close_handle.argtypes = [wintypes.HANDLE]
    close_handle.restype = wintypes.BOOL

    invalid_handle = ctypes.c_void_p(-1).value
    generic_read = 0x80000000
    share_all = 0x00000001 | 0x00000002 | 0x00000004
    open_existing = 3
    normal_attr = 0x00000080

    handle = create_file(
        str(path),
        generic_read,
        share_all,
        None,
        open_existing,
        normal_attr,
        None,
    )
    if handle == invalid_handle or handle is None:
        err = ctypes.get_last_error()
        raise PermissionError(f"Win32 CreateFileW failed with error {err}")

    try:
        chunks: list[bytes] = []
        buf = ctypes.create_string_buffer(65536)
        bytes_read = wintypes.DWORD(0)
        while True:
            ok = read_file(handle, buf, len(buf), ctypes.byref(bytes_read), None)
            if not ok:
                err = ctypes.get_last_error()
                raise OSError(err, f"Win32 ReadFile failed with error {err}")
            if bytes_read.value == 0:
                break
            chunks.append(buf.raw[: bytes_read.value])
        return b"".join(chunks)
    finally:
        close_handle(handle)


def _read_workbook_snapshot(path: Path, retries: int = 3, delay_s: float = 0.08) -> bytes:
    """Read workbook bytes without locking or modifying the source file."""
    last_exc: Optional[Exception] = None
    for attempt in range(max(1, retries)):
        try:
            try:
                return path.read_bytes()
            except PermissionError:
                if os.name == "nt":
                    return _read_bytes_win32_shared(path)
                raise
        except PermissionError as exc:
            last_exc = exc
            if attempt < retries - 1:
                time.sleep(delay_s)
    assert last_exc is not None
    raise last_exc


def _format_cell_value(cell: Cell) -> Optional[str]:
    """Convert an OpenPyXL cell value to string while preserving leading zeros."""
    val = cell.value
    if val is None:
        return None
    if isinstance(val, str):
        cleaned = val.strip()
        return cleaned if cleaned else None
    if isinstance(val, bool):
        return str(val)
    if isinstance(val, (int, float)):
        if isinstance(val, float):
            if val.is_integer():
                int_val = int(val)
            else:
                return str(val).strip()
        else:
            int_val = val

        fmt = (cell.number_format or "").split(";")[0].strip().strip('"').strip()
        if fmt and _ZERO_PAD_RE.match(fmt):
            return f"{int_val:0{len(fmt)}d}"
        return str(int_val)
    if isinstance(val, (datetime, date)):
        return val.strftime("%Y-%m-%d")
    cleaned = str(val).strip()
    return cleaned if cleaned else None


def _is_formula_cell(cell: Optional[Cell]) -> bool:
    if cell is None or cell.value is None:
        return False
    return isinstance(cell.value, str) and cell.value.lstrip().startswith("=")


def _parse_horizontal_alignment(horiz: object) -> Optional[TextAlignment]:
    if not isinstance(horiz, str):
        return None
    key = horiz.strip().lower()
    if key == "left":
        return TextAlignment.LEFT
    if key == "center":
        return TextAlignment.CENTER
    if key == "right":
        return TextAlignment.RIGHT
    return None


def _read_cell_alignment(
    cell: Optional[Cell],
    ws: Optional[Any] = None,
    row_num: Optional[int] = None,
    col_idx: Optional[int] = None,
) -> Optional[TextAlignment]:
    """Read explicit horizontal alignment (left/center/right) from cell, row, or column."""
    if cell is not None:
        align_obj = getattr(cell, "alignment", None)
        parsed = _parse_horizontal_alignment(getattr(align_obj, "horizontal", None))
        if parsed is not None:
            return parsed

    if ws is not None and row_num is not None:
        row_dims = getattr(ws, "row_dimensions", None)
        if row_dims and row_num in row_dims:
            parsed = _parse_horizontal_alignment(getattr(getattr(row_dims[row_num], "alignment", None), "horizontal", None))
            if parsed is not None:
                return parsed

    if ws is not None and col_idx is not None:
        col_dims = getattr(ws, "column_dimensions", None)
        if col_dims:
            col_num = col_idx + 1
            col_letter = get_column_letter(col_num)
            if col_letter in col_dims:
                parsed = _parse_horizontal_alignment(
                    getattr(getattr(col_dims[col_letter], "alignment", None), "horizontal", None)
                )
                if parsed is not None:
                    return parsed
            for dim in col_dims.values():
                d_min = getattr(dim, "min", None)
                d_max = getattr(dim, "max", None)
                if d_min is not None and d_max is not None and d_min <= col_num <= d_max:
                    parsed = _parse_horizontal_alignment(
                        getattr(getattr(dim, "alignment", None), "horizontal", None)
                    )
                    if parsed is not None:
                        return parsed
    return None


class ExcelDataSource(BaseDataSource):
    """Reads Product Master + Barcode Master from an Excel workbook without modifying it."""

    def __init__(self, config: ExcelConfig, barcode_format: BarcodeFormat = BarcodeFormat.CODE128) -> None:
        self._config = config
        self._barcode_format = barcode_format
        self._cached_products: Optional[list[ProductRecord]] = None
        self._last_report: Optional[ExcelValidationReport] = None
        self._cache_valid: bool = False

    @property
    def source_name(self) -> str:
        return "Excel"

    @property
    def config(self) -> ExcelConfig:
        return self._config

    @property
    def cache_valid(self) -> bool:
        return self._cache_valid

    def set_barcode_format(self, fmt: BarcodeFormat) -> None:
        self._barcode_format = fmt

    def get_last_validation_report(self) -> Optional[ExcelValidationReport]:
        return self._last_report

    def _read_snapshot_bytes(self) -> tuple[Path, bytes]:
        path_str = (self._config.workbook_path or "").strip()
        if not path_str:
            raise WorkbookLoadError("No Excel workbook has been selected.")

        path = Path(path_str)
        if not path.exists():
            raise WorkbookLoadError(f"Excel workbook not found: {path}")
        if not path.is_file():
            raise WorkbookLoadError(f"Selected Excel path is not a file: {path}")

        try:
            return path, _read_workbook_snapshot(path)
        except PermissionError as exc:
            raise WorkbookLockedError(
                "The Excel workbook appears to be exclusively locked by another program. "
                "Please save in Excel and try again.",
                details=str(exc),
            ) from exc

    def _open_workbooks(self) -> tuple[Path, openpyxl.Workbook, openpyxl.Workbook]:
        path, raw_bytes = self._read_snapshot_bytes()
        last_exc: Optional[Exception] = None
        for attempt in range(3):
            try:
                wb_values = openpyxl.load_workbook(
                    filename=io.BytesIO(raw_bytes),
                    read_only=False,
                    data_only=True,
                )
                wb_formulas = openpyxl.load_workbook(
                    filename=io.BytesIO(raw_bytes),
                    read_only=True,
                    data_only=False,
                )
                return path, wb_values, wb_formulas
            except (InvalidFileException, BadZipFile, OSError) as exc:
                last_exc = exc
                if isinstance(exc, BadZipFile) and attempt < 2:
                    time.sleep(0.08)
                    continue
                break
        raise WorkbookLoadError(
            f"Unable to read Excel workbook '{path.name}'. Ensure it is a valid .xlsx/.xlsm file.",
            details=str(last_exc) if last_exc is not None else "",
        ) from last_exc

    def list_worksheets(self) -> list[str]:
        _, raw_bytes = self._read_snapshot_bytes()
        wb = openpyxl.load_workbook(filename=io.BytesIO(raw_bytes), read_only=True, data_only=True)
        try:
            return list(wb.sheetnames)
        finally:
            wb.close()

    def inspect_headers(self, worksheet_name: Optional[str] = None) -> list[str]:
        _, raw_bytes = self._read_snapshot_bytes()
        wb = openpyxl.load_workbook(filename=io.BytesIO(raw_bytes), read_only=True, data_only=True)
        try:
            ws = self._select_sheet(wb, worksheet_name or self._config.product_sheet_name, DEFAULT_PRODUCT_SHEET)
            first_row = next(ws.iter_rows(min_row=1, max_row=1), None)
            if not first_row:
                return []
            return [(_format_cell_value(cell) or f"Column {idx}") for idx, cell in enumerate(first_row, start=1)]
        finally:
            wb.close()

    def _select_sheet(self, wb: openpyxl.Workbook, requested: str, fallback_default: str) -> Any:
        target = (requested or "").strip()
        if target and target in wb.sheetnames:
            return wb[target]
        if fallback_default in wb.sheetnames:
            return wb[fallback_default]
        if not target:
            if not wb.sheetnames:
                raise WorkbookLoadError("The Excel workbook contains no worksheets.")
            return wb[wb.sheetnames[0]]
        raise WorkbookLoadError(
            f"Worksheet '{target}' was not found in the workbook. "
            f"Available sheets: {', '.join(wb.sheetnames)}"
        )

    def _resolve_columns(
        self,
        header_cells: Optional[tuple[Cell, ...]],
        logical_fields: tuple[str, ...],
        defaults: dict[str, str],
        configured_mapping: dict[str, str],
    ) -> dict[str, int]:
        header_lookup: dict[str, int] = {}
        if header_cells:
            for idx, cell in enumerate(header_cells):
                text = _format_cell_value(cell)
                if text:
                    header_lookup.setdefault(_normalize_header(text), idx)

        mapping: dict[str, int] = {}
        for default_pos, field in enumerate(logical_fields):
            spec = (configured_mapping.get(field) or defaults[field]).strip()
            col_idx = self._resolve_single_column(spec, default_pos, header_lookup)
            if col_idx is not None:
                mapping[field] = col_idx
        return mapping

    def _resolve_single_column(
        self,
        spec: str,
        default_pos: int,
        header_lookup: dict[str, int],
    ) -> Optional[int]:
        if not self._config.has_header_row:
            if spec.isdigit():
                idx = int(spec) - 1
                return idx if idx >= 0 else None
            if spec.isalpha() and len(spec) <= 3:
                return column_index_from_string(spec.upper()) - 1
            return default_pos

        norm_spec = _normalize_header(spec)
        if norm_spec in header_lookup:
            return header_lookup[norm_spec]

        if spec.isdigit():
            idx = int(spec) - 1
            return idx if idx >= 0 else None
        if spec.isalpha() and len(spec) <= 3 and spec.upper() != "NEW":
            try:
                return column_index_from_string(spec.upper()) - 1
            except ValueError:
                pass
        return None

    def _load_and_validate_internal(self) -> tuple[list[ProductRecord], ExcelValidationReport]:
        path, wb_val, wb_form = self._open_workbooks()
        issues: list[ValidationIssue] = []
        now = datetime.now()

        try:
            ws_prod_val = self._select_sheet(
                wb_val, self._config.product_sheet_name, DEFAULT_PRODUCT_SHEET
            )
            prod_sheet_name = ws_prod_val.title
            ws_prod_form = wb_form[prod_sheet_name]

            # Barcode Master lookup (authoritative source)
            barcode_sheet_name = (self._config.barcode_sheet_name or DEFAULT_BARCODE_SHEET).strip()
            barcode_sheet_found = barcode_sheet_name in wb_val.sheetnames
            barcode_master: dict[str, tuple[str, str, int]] = {}  # item_no -> (product_name, barcode_no, row_num)
            barcode_item_rows: dict[str, list[int]] = {}
            barcode_owners: dict[str, list[str]] = {}  # barcode_no -> [item_no, ...]
            barcode_count = 0

            if barcode_sheet_found:
                ws_bc = wb_val[barcode_sheet_name]
                bc_header = next(ws_bc.iter_rows(min_row=1, max_row=1), None) if self._config.has_header_row else None
                bc_col = self._resolve_columns(
                    bc_header,
                    BARCODE_LOGICAL_FIELDS,
                    DEFAULT_BARCODE_HEADERS,
                    self._config.barcode_column_mapping,
                )
                missing_bc_cols = [f for f in ("item_no", "barcode_no") if f not in bc_col]
                if missing_bc_cols:
                    readable = ", ".join(DEFAULT_BARCODE_HEADERS[m] for m in missing_bc_cols)
                    issues.append(
                        ValidationIssue(
                            code="BARCODE_SHEET_MISSING_COLS",
                            severity=ValidationSeverity.ERROR,
                            sheet=barcode_sheet_name,
                            message=f"Barcode Master is missing required column(s): {readable}.",
                        )
                    )
                else:
                    start_row = 2 if self._config.has_header_row else 1
                    item_idx = bc_col["item_no"]
                    name_idx = bc_col.get("product_name")
                    code_idx = bc_col["barcode_no"]

                    for row_num, row in enumerate(ws_bc.iter_rows(min_row=start_row), start=start_row):
                        item_val = _format_cell_value(row[item_idx]) if item_idx < len(row) else None
                        if not item_val:
                            continue
                        barcode_count += 1
                        bc_name = (_format_cell_value(row[name_idx]) if (name_idx is not None and name_idx < len(row)) else None) or ""
                        bc_code = (_format_cell_value(row[code_idx]) if code_idx < len(row) else None) or ""

                        barcode_item_rows.setdefault(item_val, []).append(row_num)
                        if not bc_name:
                            issues.append(
                                ValidationIssue(
                                    code="BARCODE_BLANK_PRODUCT_NAME",
                                    severity=ValidationSeverity.WARNING,
                                    sheet=barcode_sheet_name,
                                    item_no=item_val,
                                    row_number=row_num,
                                    message=f"Blank Product Name in Barcode Master for Item No. '{item_val}' (row {row_num}).",
                                )
                            )
                        if not bc_code:
                            issues.append(
                                ValidationIssue(
                                    code="BARCODE_BLANK_NUMBER",
                                    severity=ValidationSeverity.WARNING,
                                    sheet=barcode_sheet_name,
                                    item_no=item_val,
                                    row_number=row_num,
                                    message=f"Blank Barcode No. in Barcode Master for Item No. '{item_val}' (row {row_num}).",
                                )
                            )
                        else:
                            if bc_code in _EXCEL_ERR_LITERALS:
                                issues.append(
                                    ValidationIssue(
                                        code="BARCODE_EXCEL_ERROR",
                                        severity=ValidationSeverity.ERROR,
                                        sheet=barcode_sheet_name,
                                        item_no=item_val,
                                        row_number=row_num,
                                        message=f"Excel error '{bc_code}' in Barcode Master for Item No. '{item_val}'.",
                                    )
                                )
                            else:
                                barcode_owners.setdefault(bc_code, []).append(item_val)
                                valid_bc, bc_err = validate_barcode_data(bc_code, self._barcode_format)
                                if not valid_bc:
                                    issues.append(
                                        ValidationIssue(
                                            code="BARCODE_INVALID_FORMAT",
                                            severity=ValidationSeverity.WARNING,
                                            sheet=barcode_sheet_name,
                                            item_no=item_val,
                                            row_number=row_num,
                                            message=f"Item No. '{item_val}' barcode '{bc_code}' invalid for {self._barcode_format.value.upper()}: {bc_err}",
                                        )
                                    )

                        # Keep first entry on duplicate Item No.
                        barcode_master.setdefault(item_val, (bc_name, bc_code, row_num))
            else:
                issues.append(
                    ValidationIssue(
                        code="BARCODE_SHEET_MISSING",
                        severity=ValidationSeverity.WARNING,
                        sheet=barcode_sheet_name,
                        message=(
                            f"Worksheet '{barcode_sheet_name}' not found. "
                            "Barcode Master is the authoritative source for assigned barcodes."
                        ),
                    )
                )

            # Duplicate Item No. in Barcode Master
            for item_val, rows in barcode_item_rows.items():
                if len(rows) > 1:
                    issues.append(
                        ValidationIssue(
                            code="DUPLICATE_ITEM_BARCODE_MASTER",
                            severity=ValidationSeverity.ERROR,
                            sheet=barcode_sheet_name,
                            item_no=item_val,
                            row_number=rows[0],
                            message=f"Duplicate Item No. '{item_val}' in Barcode Master (rows {', '.join(map(str, rows))}).",
                        )
                    )

            # Duplicate Barcode No. across different Item Nos.
            dup_barcodes: dict[str, list[str]] = {}
            for bc_code, owners in barcode_owners.items():
                unique_owners = list(dict.fromkeys(owners))
                if len(unique_owners) > 1:
                    dup_barcodes[bc_code] = unique_owners
                    sev = (
                        ValidationSeverity.ERROR
                        if self._config.enforce_unique_barcodes
                        else ValidationSeverity.WARNING
                    )
                    issues.append(
                        ValidationIssue(
                            code="DUPLICATE_BARCODE_NO",
                            severity=sev,
                            sheet=barcode_sheet_name,
                            item_no=unique_owners[0],
                            message=(
                                f"Duplicate Barcode No. '{bc_code}' assigned to multiple items: "
                                f"{', '.join(unique_owners)}."
                            ),
                        )
                    )

            # Product Master loading
            prod_header = next(ws_prod_val.iter_rows(min_row=1, max_row=1), None) if self._config.has_header_row else None
            prod_col = self._resolve_columns(
                prod_header,
                PRODUCT_LOGICAL_FIELDS,
                DEFAULT_PRODUCT_HEADERS,
                self._config.product_column_mapping,
            )
            missing_prod_cols = [f for f in ("item_no", "product_name") if f not in prod_col]
            if missing_prod_cols:
                readable = ", ".join(DEFAULT_PRODUCT_HEADERS[m] for m in missing_prod_cols)
                report = ExcelValidationReport(
                    ok=False,
                    workbook_name=path.name,
                    workbook_path=str(path),
                    product_sheet=prod_sheet_name,
                    barcode_sheet=barcode_sheet_name,
                    barcode_sheet_found=barcode_sheet_found,
                    barcode_count=barcode_count,
                    issues=[
                        *issues,
                        ValidationIssue(
                            code="PRODUCT_SHEET_MISSING_COLS",
                            severity=ValidationSeverity.ERROR,
                            sheet=prod_sheet_name,
                            message=f"Required column(s) missing in '{prod_sheet_name}': {readable}.",
                        ),
                    ],
                    loaded_at=now,
                    error_message=f"Required column(s) missing in '{prod_sheet_name}': {readable}.",
                )
                return [], report

            start_row = 2 if self._config.has_header_row else 1
            item_idx = prod_col["item_no"]
            bc_raw_idx = prod_col.get("barcode_no")

            prod_item_rows: dict[str, list[int]] = {}
            products: list[ProductRecord] = []
            seen_product_items: set[str] = set()
            matched_barcode_count = 0
            missing_barcode_count = 0
            formula_rows_detected = 0
            unresolved_formula_rows = 0

            val_iter = ws_prod_val.iter_rows(min_row=start_row)
            form_iter = ws_prod_form.iter_rows(min_row=start_row)

            for row_num, (val_row, form_row) in enumerate(zip(val_iter, form_iter), start=start_row):
                item_no = _format_cell_value(val_row[item_idx]) if item_idx < len(val_row) else None
                if not item_no:
                    continue

                seen_product_items.add(item_no)
                prod_item_rows.setdefault(item_no, []).append(row_num)

                def get_field(field_name: str) -> Optional[str]:
                    idx = prod_col.get(field_name)
                    if idx is None or idx >= len(val_row):
                        return None
                    return _format_cell_value(val_row[idx])

                def get_field_alignment(field_name: str) -> Optional[TextAlignment]:
                    idx = prod_col.get(field_name)
                    if idx is None:
                        return None
                    cell = val_row[idx] if idx < len(val_row) else None
                    return _read_cell_alignment(cell, ws=ws_prod_val, row_num=row_num, col_idx=idx)

                product_name = get_field("product_name") or ""
                raw_lines = [get_field(f"line_{i}") for i in range(1, 7)]
                raw_alignments = [get_field_alignment(f"line_{i}") for i in range(1, 7)]
                populated = [
                    StickerLine(line_number=i + 1, text=txt, alignment=raw_alignments[i])
                    for i, txt in enumerate(raw_lines)
                    if txt
                ]
                row_warnings: list[str] = []

                if not product_name:
                    msg = f"Blank Product Name for Item No. '{item_no}' (row {row_num})."
                    row_warnings.append(msg)
                    issues.append(
                        ValidationIssue(
                            code="PRODUCT_BLANK_NAME",
                            severity=ValidationSeverity.ERROR,
                            sheet=prod_sheet_name,
                            item_no=item_no,
                            row_number=row_num,
                            message=msg,
                        )
                    )

                if not populated:
                    msg = f"All sticker lines (Line 1–Line 6) are empty for Item No. '{item_no}' (row {row_num})."
                    row_warnings.append(msg)
                    issues.append(
                        ValidationIssue(
                            code="PRODUCT_EMPTY_LINES",
                            severity=ValidationSeverity.WARNING,
                            sheet=prod_sheet_name,
                            item_no=item_no,
                            row_number=row_num,
                            message=msg,
                        )
                    )

                # Inspect Product Master Barcode No. cell for formula preservation & cached value check
                pm_raw: Optional[str] = None
                pm_has_formula = False
                if bc_raw_idx is not None:
                    val_cell = val_row[bc_raw_idx] if bc_raw_idx < len(val_row) else None
                    form_cell = form_row[bc_raw_idx] if bc_raw_idx < len(form_row) else None
                    pm_raw = _format_cell_value(val_cell) if val_cell is not None else None
                    pm_has_formula = _is_formula_cell(form_cell)
                    if pm_has_formula:
                        formula_rows_detected += 1
                        if pm_raw is None or pm_raw in _EXCEL_ERR_LITERALS:
                            unresolved_formula_rows += 1
                            issues.append(
                                ValidationIssue(
                                    code="FORMULA_UNRESOLVED",
                                    severity=ValidationSeverity.INFO,
                                    sheet=prod_sheet_name,
                                    item_no=item_no,
                                    row_number=row_num,
                                    message=(
                                        f"Item No. '{item_no}' has an Excel formula in Barcode No. "
                                        "without a cached value; SmartLabel resolved directly from Barcode Master."
                                    ),
                                )
                            )

                # Authoritative lookup in Barcode Master (Item No. -> Barcode No.)
                resolved_bc = ""
                bc_from_master = False
                bc_status = "missing"
                bc_warning: Optional[str] = None

                if barcode_sheet_found and item_no in barcode_master:
                    bm_name, bm_code, _bm_row = barcode_master[item_no]
                    bc_from_master = True
                    if bm_code and bm_code not in _EXCEL_ERR_LITERALS:
                        resolved_bc = bm_code
                        matched_barcode_count += 1
                        valid_bc, bc_err = validate_barcode_data(resolved_bc, self._barcode_format)
                        if not valid_bc:
                            bc_status = "invalid"
                            bc_warning = f"Barcode '{resolved_bc}' invalid for {self._barcode_format.value.upper()}: {bc_err}"
                            row_warnings.append(bc_warning)
                        elif resolved_bc in dup_barcodes and self._config.enforce_unique_barcodes:
                            bc_status = "duplicate"
                            bc_warning = (
                                f"Duplicate Barcode No. '{resolved_bc}' shared with: "
                                f"{', '.join(dup_barcodes[resolved_bc])}."
                            )
                            row_warnings.append(bc_warning)
                        else:
                            bc_status = "valid"

                        # Cross-check Product Name between sheets
                        if bm_name and product_name and _normalize_name(bm_name) != _normalize_name(product_name):
                            mm_msg = (
                                f"Product Name mismatch for Item No. '{item_no}': "
                                f"Product Master='{product_name}' vs Barcode Master='{bm_name}'."
                            )
                            row_warnings.append(mm_msg)
                            issues.append(
                                ValidationIssue(
                                    code="PRODUCT_NAME_MISMATCH",
                                    severity=ValidationSeverity.WARNING,
                                    sheet=prod_sheet_name,
                                    item_no=item_no,
                                    row_number=row_num,
                                    message=mm_msg,
                                )
                            )

                        # Cross-check cached Product Master value if present and not an error literal
                        if pm_raw and pm_raw not in _EXCEL_ERR_LITERALS and pm_raw != resolved_bc:
                            diff_msg = (
                                f"Barcode mismatch for Item No. '{item_no}': "
                                f"Product Master='{pm_raw}' vs authoritative Barcode Master='{resolved_bc}'."
                            )
                            row_warnings.append(diff_msg)
                            issues.append(
                                ValidationIssue(
                                    code="BARCODE_CACHE_MISMATCH",
                                    severity=ValidationSeverity.WARNING,
                                    sheet=prod_sheet_name,
                                    item_no=item_no,
                                    row_number=row_num,
                                    message=diff_msg,
                                )
                            )
                    else:
                        missing_barcode_count += 1
                        bc_status = "missing"
                        bc_warning = f"Barcode mapping in Barcode Master is blank for Item No. '{item_no}'."
                        row_warnings.append(bc_warning)
                else:
                    missing_barcode_count += 1
                    if not barcode_sheet_found and pm_raw and pm_raw not in _EXCEL_ERR_LITERALS:
                        # Do NOT silently fabricate; only note if Barcode Master sheet missing
                        bc_status = "missing"
                        bc_warning = (
                            f"Barcode Master worksheet '{barcode_sheet_name}' not found for Item No. '{item_no}'. "
                            "Add Barcode Master mapping before barcode printing."
                        )
                    else:
                        bc_status = "missing"
                        bc_warning = f"No Barcode Master mapping found for Item No. '{item_no}'."
                    row_warnings.append(bc_warning)
                    issues.append(
                        ValidationIssue(
                            code="BARCODE_MAPPING_MISSING",
                            severity=ValidationSeverity.WARNING,
                            sheet=prod_sheet_name,
                            item_no=item_no,
                            row_number=row_num,
                            message=bc_warning,
                        )
                    )

                products.append(
                    ProductRecord(
                        item_no=item_no,
                        product_name=product_name,
                        barcode_no=resolved_bc,
                        barcode_from_master=bc_from_master,
                        barcode_status=bc_status,
                        barcode_warning=bc_warning,
                        product_master_barcode_raw=pm_raw,
                        product_master_has_formula=pm_has_formula,
                        raw_lines=raw_lines,
                        populated_lines=populated,
                        source_name=self.source_name,
                        row_number=row_num,
                        warnings=row_warnings,
                    )
                )

            # Duplicate Item No. in Product Master
            dup_prod_items = {k: v for k, v in prod_item_rows.items() if len(v) > 1}
            for item_val, rows in dup_prod_items.items():
                issues.append(
                    ValidationIssue(
                        code="DUPLICATE_ITEM_PRODUCT_MASTER",
                        severity=ValidationSeverity.ERROR,
                        sheet=prod_sheet_name,
                        item_no=item_val,
                        row_number=rows[0],
                        message=f"Duplicate Item No. '{item_val}' in Product Master (rows {', '.join(map(str, rows))}).",
                    )
                )

            # Orphan Item Nos in Barcode Master not present in Product Master
            orphan_items = sorted(k for k in barcode_master.keys() if k not in seen_product_items)
            for item_val in orphan_items:
                issues.append(
                    ValidationIssue(
                        code="ORPHAN_BARCODE_ITEM",
                        severity=ValidationSeverity.WARNING,
                        sheet=barcode_sheet_name,
                        item_no=item_val,
                        row_number=barcode_master[item_val][2],
                        message=f"Item No. '{item_val}' exists in Barcode Master but not in Product Master.",
                    )
                )

            report = ExcelValidationReport(
                ok=True,
                workbook_name=path.name,
                workbook_path=str(path),
                product_sheet=prod_sheet_name,
                barcode_sheet=barcode_sheet_name,
                barcode_sheet_found=barcode_sheet_found,
                product_count=len(products),
                barcode_count=barcode_count,
                matched_barcode_count=matched_barcode_count,
                missing_barcode_count=missing_barcode_count,
                duplicate_item_nos=dup_prod_items,
                duplicate_barcodes=dup_barcodes,
                orphan_barcode_items=orphan_items,
                formula_rows_detected=formula_rows_detected,
                unresolved_formula_rows=unresolved_formula_rows,
                issues=issues,
                loaded_at=now,
            )
            return products, report
        finally:
            wb_val.close()
            wb_form.close()

    def reload_and_validate(self) -> ExcelValidationReport:
        """Explicitly reload and validate the workbook; invalidate cache on failure."""
        try:
            products, report = self._load_and_validate_internal()
        except (WorkbookLoadError, WorkbookLockedError) as exc:
            self._cached_products = None
            self._cache_valid = False
            failed_report = ExcelValidationReport(
                ok=False,
                workbook_name=Path(self._config.workbook_path).name if self._config.workbook_path else "",
                workbook_path=self._config.workbook_path,
                product_sheet=self._config.product_sheet_name,
                barcode_sheet=self._config.barcode_sheet_name,
                error_message=exc.user_message,
                issues=[
                    ValidationIssue(
                        code="WORKBOOK_LOAD_FAILED",
                        severity=ValidationSeverity.ERROR,
                        sheet="",
                        message=exc.user_message,
                    )
                ],
                loaded_at=datetime.now(),
            )
            self._last_report = failed_report
            raise ExcelReloadError(exc.user_message, details=exc.details) from exc

        if not report.ok:
            self._cached_products = None
            self._cache_valid = False
            self._last_report = report
            return report

        self._cached_products = products
        self._cache_valid = True
        self._last_report = report
        return report

    def _ensure_loaded(self) -> list[ProductRecord]:
        if not self._cache_valid or self._cached_products is None:
            report = self.reload_and_validate()
            if not report.ok or self._cached_products is None:
                raise WorkbookLoadError(report.error_message or "Workbook validation failed.")
        return self._cached_products

    def test_connection(self) -> ConnectionTestResult:
        try:
            report = self.reload_and_validate()
        except ExcelReloadError as exc:
            return ConnectionTestResult(ok=False, source_name=self.source_name, message=exc.user_message)

        if not report.ok:
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message=report.error_message or "Excel workbook validation failed.",
                details=[i.message for i in report.issues[:5]],
            )

        details = [
            f"Workbook: {report.workbook_name}",
            f"Product sheet: {report.product_sheet} ({report.product_count} items)",
            f"Barcode sheet: {report.barcode_sheet} ({'found' if report.barcode_sheet_found else 'MISSING'}, {report.barcode_count} records)",
            f"Matched barcodes: {report.matched_barcode_count} / {report.product_count}",
        ]
        if report.error_count:
            details.append(f"Validation errors: {report.error_count}")
        if report.warning_count:
            details.append(f"Validation warnings: {report.warning_count}")

        return ConnectionTestResult(
            ok=True,
            source_name=self.source_name,
            message=f"Excel ready ({report.product_sheet}: {report.product_count} products).",
            details=details,
        )

    def list_products(self, limit: int = 1000) -> list[ProductRecord]:
        return list(self._ensure_loaded()[:limit])

    def search(self, query: str) -> LookupResult:
        """Search exact Item No. first; otherwise case-insensitive partial Product Name."""
        target = (query or "").strip()
        if not target:
            return LookupResult(
                found=False,
                query="",
                source_name=self.source_name,
                error_message="Please enter an Item No. or Product Name.",
            )

        products = self._ensure_loaded()

        # 1. Exact Item No. match (preserves leading zeros strictly!)
        exact_matches = [p for p in products if p.item_no == target]
        if exact_matches:
            first = exact_matches[0]
            warnings = list(first.warnings)
            dup_count = len(exact_matches)
            if dup_count > 1:
                rows = ", ".join(str(p.row_number) for p in exact_matches if p.row_number is not None)
                warnings.insert(
                    0,
                    f"Duplicate Item No. '{target}' detected ({dup_count} rows: {rows}). "
                    f"Showing first match from row {first.row_number}.",
                )
            return LookupResult(
                found=True,
                query=target,
                item_no=first.item_no,
                product=first,
                matches=exact_matches,
                duplicate_count=dup_count,
                warnings=warnings,
                source_name=self.source_name,
            )

        # 2. Case-insensitive partial Product Name match
        needle = target.lower()
        name_matches = [p for p in products if needle in p.product_name.lower()]
        if not name_matches:
            return LookupResult(
                found=False,
                query=target,
                source_name=self.source_name,
                error_message=f"PRODUCT NOT FOUND for '{target}'.",
            )

        if len(name_matches) == 1:
            only = name_matches[0]
            return LookupResult(
                found=True,
                query=target,
                item_no=only.item_no,
                product=only,
                matches=[only],
                duplicate_count=1,
                warnings=list(only.warnings),
                source_name=self.source_name,
            )

        # Multiple Product Name matches -> caller displays selection list
        return LookupResult(
            found=True,
            query=target,
            matches=name_matches,
            warnings=[f"{len(name_matches)} products matched '{target}'. Please select the exact item."],
            source_name=self.source_name,
        )
