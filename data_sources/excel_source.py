"""Read-only Excel worksheet data source using OpenPyXL."""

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
from openpyxl.utils import column_index_from_string
from openpyxl.utils.exceptions import InvalidFileException

from config.constants import DEFAULT_COLUMN_HEADERS, LOGICAL_FIELDS
from data_sources.base import BaseDataSource, ConnectionTestResult
from models.exceptions import WorkbookLoadError, WorkbookLockedError
from models.product import LookupResult, ProductRecord, StickerLine
from models.settings import ExcelConfig

logger = logging.getLogger("smartlabel.excel")

_ZERO_PAD_RE = re.compile(r"^0+$")


def _normalize_header(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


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
    share_all = 0x00000001 | 0x00000002 | 0x00000004  # READ | WRITE | DELETE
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
    """Read workbook bytes without locking the source file, retrying brief Excel save locks."""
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


class ExcelDataSource(BaseDataSource):
    """Reads product and sticker data from one Excel worksheet without modifying it."""

    def __init__(self, config: ExcelConfig) -> None:
        self._config = config

    @property
    def source_name(self) -> str:
        return "Excel"

    @property
    def config(self) -> ExcelConfig:
        return self._config

    def _open_workbook(self) -> openpyxl.Workbook:
        path_str = (self._config.workbook_path or "").strip()
        if not path_str:
            raise WorkbookLoadError("No Excel workbook has been selected.")

        path = Path(path_str)
        if not path.exists():
            raise WorkbookLoadError(f"Excel workbook not found: {path}")
        if not path.is_file():
            raise WorkbookLoadError(f"Selected Excel path is not a file: {path}")

        last_exc: Optional[Exception] = None
        for attempt in range(3):
            try:
                raw_bytes = _read_workbook_snapshot(path)
                return openpyxl.load_workbook(
                    filename=io.BytesIO(raw_bytes),
                    read_only=True,
                    data_only=True,
                )
            except PermissionError as exc:
                raise WorkbookLockedError(
                    "The Excel workbook appears to be exclusively locked by another program. "
                    "Please save in Excel and try again.",
                    details=str(exc),
                ) from exc
            except (InvalidFileException, BadZipFile, OSError) as exc:
                last_exc = exc
                if isinstance(exc, BadZipFile) and attempt < 2:
                    time.sleep(0.08)
                    continue
                break

        raise WorkbookLoadError(
            f"Unable to read the Excel workbook '{path.name}'. Ensure it is a valid .xlsx/.xlsm file.",
            details=str(last_exc) if last_exc is not None else "",
        ) from last_exc

    def list_worksheets(self) -> list[str]:
        """Return sheet names present in the configured workbook."""
        wb = self._open_workbook()
        try:
            return list(wb.sheetnames)
        finally:
            wb.close()

    def inspect_headers(self, worksheet_name: Optional[str] = None) -> list[str]:
        """Return the raw first-row header texts from the target worksheet."""
        wb = self._open_workbook()
        try:
            ws = self._select_worksheet(wb, worksheet_name)
            first_row = next(ws.iter_rows(min_row=1, max_row=1), None)
            if not first_row:
                return []
            return [(_format_cell_value(cell) or f"Column {idx}") for idx, cell in enumerate(first_row, start=1)]
        finally:
            wb.close()

    def _select_worksheet(self, wb: openpyxl.Workbook, override_name: Optional[str] = None) -> Any:
        target = (override_name or self._config.worksheet_name or "").strip()
        if not target:
            if not wb.sheetnames:
                raise WorkbookLoadError("The Excel workbook contains no worksheets.")
            return wb[wb.sheetnames[0]]
        if target not in wb.sheetnames:
            raise WorkbookLoadError(
                f"Worksheet '{target}' was not found in the workbook. Available sheets: {', '.join(wb.sheetnames)}"
            )
        return wb[target]

    def _resolve_column_indices(self, header_cells: Optional[tuple[Cell, ...]]) -> dict[str, int]:
        """Map each logical field to a 0-based column index."""
        header_lookup: dict[str, int] = {}
        if header_cells:
            for idx, cell in enumerate(header_cells):
                text = _format_cell_value(cell)
                if text:
                    norm = _normalize_header(text)
                    header_lookup.setdefault(norm, idx)

        mapping: dict[str, int] = {}
        for default_pos, field in enumerate(LOGICAL_FIELDS):
            spec = (self._config.column_mapping.get(field) or DEFAULT_COLUMN_HEADERS[field]).strip()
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

        # Allow explicit 1-based column number or column letter (e.g., "1", "A")
        if spec.isdigit():
            idx = int(spec) - 1
            return idx if idx >= 0 else None
        if spec.isalpha() and len(spec) <= 3 and spec.upper() != "NEW":
            try:
                return column_index_from_string(spec.upper()) - 1
            except ValueError:
                pass
        return None

    def test_connection(self) -> ConnectionTestResult:
        try:
            wb = self._open_workbook()
        except Exception as exc:
            msg = getattr(exc, "user_message", str(exc))
            return ConnectionTestResult(ok=False, source_name=self.source_name, message=msg)

        try:
            ws = self._select_worksheet(wb)
            rows_iter = ws.iter_rows()
            header_row = next(rows_iter, None) if self._config.has_header_row else None
            col_map = self._resolve_column_indices(header_row)

            missing = [f for f in ("plan_no", "product_name", "sticker_code") if f not in col_map]
            if missing:
                readable = ", ".join(DEFAULT_COLUMN_HEADERS[m] for m in missing)
                return ConnectionTestResult(
                    ok=False,
                    source_name=self.source_name,
                    message=f"Required column(s) not mapped or not found in worksheet '{ws.title}': {readable}.",
                    details=[f"Worksheet: {ws.title}", f"Missing mappings: {readable}"],
                )

            duplicates = self._scan_duplicates_in_ws(ws)
            row_count = self._count_nonempty_plans(ws, col_map["plan_no"])
            details = [
                f"Workbook: {Path(self._config.workbook_path).name}",
                f"Worksheet: {ws.title}",
                f"Mapped fields: {len(col_map)} / {len(LOGICAL_FIELDS)}",
                f"Indexed product rows: {row_count}",
            ]
            if duplicates:
                details.append(f"Warning: {len(duplicates)} duplicate Plan No(s) detected.")

            return ConnectionTestResult(
                ok=True,
                source_name=self.source_name,
                message=f"Excel ready ({ws.title}, {row_count} products).",
                details=details,
            )
        except Exception as exc:
            msg = getattr(exc, "user_message", str(exc))
            return ConnectionTestResult(ok=False, source_name=self.source_name, message=msg)
        finally:
            wb.close()

    def _count_nonempty_plans(self, ws: Any, plan_col_idx: int) -> int:
        start_row = 2 if self._config.has_header_row else 1
        count = 0
        for row in ws.iter_rows(min_row=start_row):
            if plan_col_idx < len(row) and _format_cell_value(row[plan_col_idx]):
                count += 1
        return count

    def _scan_duplicates_in_ws(self, ws: Any) -> dict[str, list[int]]:
        rows_iter = ws.iter_rows()
        header_row = next(rows_iter, None) if self._config.has_header_row else None
        col_map = self._resolve_column_indices(header_row)
        if "plan_no" not in col_map:
            return {}

        plan_idx = col_map["plan_no"]
        seen: dict[str, list[int]] = {}
        start_row = 2 if self._config.has_header_row else 1
        for row_num, row in enumerate(ws.iter_rows(min_row=start_row), start=start_row):
            if plan_idx < len(row):
                plan_val = _format_cell_value(row[plan_idx])
                if plan_val:
                    seen.setdefault(plan_val, []).append(row_num)
        return {k: v for k, v in seen.items() if len(v) > 1}

    def scan_duplicate_plans(self) -> dict[str, list[int]]:
        wb = self._open_workbook()
        try:
            ws = self._select_worksheet(wb)
            return self._scan_duplicates_in_ws(ws)
        finally:
            wb.close()

    def list_available_plans(self, limit: int = 100) -> list[str]:
        wb = self._open_workbook()
        try:
            ws = self._select_worksheet(wb)
            header_row = next(ws.iter_rows(min_row=1, max_row=1), None) if self._config.has_header_row else None
            col_map = self._resolve_column_indices(header_row)
            if "plan_no" not in col_map:
                return []
            plan_idx = col_map["plan_no"]
            start_row = 2 if self._config.has_header_row else 1
            plans: list[str] = []
            for row in ws.iter_rows(min_row=start_row):
                if plan_idx < len(row):
                    val = _format_cell_value(row[plan_idx])
                    if val:
                        plans.append(val)
                        if len(plans) >= limit:
                            break
            return plans
        finally:
            wb.close()

    def _build_product_record(
        self,
        plan_no: str,
        row_num: int,
        row: tuple[Cell, ...],
        col_map: dict[str, int],
        warnings: list[str],
    ) -> ProductRecord:
        def get_field(field_name: str) -> Optional[str]:
            idx = col_map.get(field_name)
            if idx is None or idx >= len(row):
                return None
            return _format_cell_value(row[idx])

        product_name = get_field("product_name") or ""
        sticker_code = get_field("sticker_code") or ""
        raw_lines = [get_field(f"line_{i}") for i in range(1, 7)]
        populated = [
            StickerLine(line_number=i + 1, text=txt)
            for i, txt in enumerate(raw_lines)
            if txt
        ]

        if not product_name:
            warnings.append(f"Product Name is missing on row {row_num} for Plan No. '{plan_no}'.")
        if not sticker_code:
            warnings.append(f"Sticker Code is missing on row {row_num} for Plan No. '{plan_no}'.")
        if not populated:
            warnings.append(f"All sticker content lines (Line 1–Line 6) are empty on row {row_num}.")

        return ProductRecord(
            plan_no=plan_no,
            product_name=product_name,
            sticker_code=sticker_code,
            raw_lines=raw_lines,
            populated_lines=populated,
            source_name=self.source_name,
            row_number=row_num,
            warnings=warnings,
        )

    def list_products(self, limit: int = 500) -> list[ProductRecord]:
        """Read product rows from the worksheet without locking the workbook."""
        wb = self._open_workbook()
        try:
            ws = self._select_worksheet(wb)
            header_row = next(ws.iter_rows(min_row=1, max_row=1), None) if self._config.has_header_row else None
            col_map = self._resolve_column_indices(header_row)
            if "plan_no" not in col_map or "product_name" not in col_map:
                return []

            plan_idx = col_map["plan_no"]
            start_row = 2 if self._config.has_header_row else 1
            products: list[ProductRecord] = []
            for row_num, row in enumerate(ws.iter_rows(min_row=start_row), start=start_row):
                if plan_idx >= len(row):
                    continue
                plan_val = _format_cell_value(row[plan_idx])
                if not plan_val:
                    continue
                warnings: list[str] = []
                products.append(self._build_product_record(plan_val, row_num, row, col_map, warnings))
                if len(products) >= limit:
                    break
            return products
        finally:
            wb.close()

    def lookup_plan(self, plan_no: str) -> LookupResult:
        target = (plan_no or "").strip()
        if not target:
            return LookupResult(
                found=False,
                plan_no="",
                source_name=self.source_name,
                error_message="Please enter a Plan No.",
            )

        wb = self._open_workbook()
        try:
            ws = self._select_worksheet(wb)
            header_row = next(ws.iter_rows(min_row=1, max_row=1), None) if self._config.has_header_row else None
            col_map = self._resolve_column_indices(header_row)

            if "plan_no" not in col_map or "product_name" not in col_map:
                raise WorkbookLoadError(
                    "Excel column mapping is incomplete. Ensure 'Plan No.' and 'Product Name' columns are mapped."
                )

            plan_idx = col_map["plan_no"]
            start_row = 2 if self._config.has_header_row else 1

            matching_rows: list[tuple[int, tuple[Cell, ...]]] = []
            for row_num, row in enumerate(ws.iter_rows(min_row=start_row), start=start_row):
                if plan_idx < len(row):
                    val = _format_cell_value(row[plan_idx])
                    if val == target:
                        matching_rows.append((row_num, row))

            if not matching_rows:
                return LookupResult(
                    found=False,
                    plan_no=target,
                    source_name=self.source_name,
                    error_message=f"PRODUCT NOT FOUND for Plan No. '{target}'.",
                )

            first_row_num, first_row = matching_rows[0]
            warnings: list[str] = []
            duplicate_count = len(matching_rows)
            if duplicate_count > 1:
                row_list = ", ".join(str(r[0]) for r in matching_rows)
                warnings.append(
                    f"Duplicate Plan No. '{target}' detected ({duplicate_count} rows: {row_list}). "
                    f"Showing first match from row {first_row_num}."
                )

            record = self._build_product_record(target, first_row_num, first_row, col_map, warnings)
            return LookupResult(
                found=True,
                plan_no=target,
                product=record,
                duplicate_count=duplicate_count,
                warnings=warnings,
                source_name=self.source_name,
            )
        finally:
            wb.close()
