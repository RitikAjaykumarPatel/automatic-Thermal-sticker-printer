"""Product, lookup, and Excel validation domain models."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from models.layout import TextAlignment


class StickerLine(BaseModel):
    """Represents a single populated sticker line preserving its original slot (1..6)."""

    line_number: int = Field(..., ge=1, le=6)
    text: str = Field(..., min_length=1)
    alignment: Optional[TextAlignment] = None
    italic: bool = False
    underline: bool = False


class ProductRecord(BaseModel):
    """Normalized product record retrieved from a product worksheet."""

    item_no: str = Field(..., min_length=1)
    product_name: str = Field(default="")
    barcode_no: str = Field(default="")
    barcode_from_master: bool = False
    barcode_status: str = Field(default="missing")  # valid | missing | invalid | duplicate | mismatch
    barcode_warning: Optional[str] = None
    product_master_barcode_raw: Optional[str] = None
    product_master_has_formula: bool = False
    raw_lines: list[Optional[str]] = Field(default_factory=lambda: [None] * 6)
    populated_lines: list[StickerLine] = Field(default_factory=list)
    source_name: str = Field(default="Excel")
    row_number: Optional[int] = None
    warnings: list[str] = Field(default_factory=list)

    @field_validator("item_no", "barcode_no", mode="before")
    @classmethod
    def normalize_code_str(cls, v: object) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @field_validator("product_name", mode="before")
    @classmethod
    def normalize_str(cls, v: object) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @property
    def populated_count(self) -> int:
        return len(self.populated_lines)

    @property
    def header_line(self) -> Optional[StickerLine]:
        """Zone 1 strictly displays Line 1 only."""
        for line in self.populated_lines:
            if line.line_number == 1:
                return line
        return None

    @property
    def body_lines(self) -> list[StickerLine]:
        """Zone 2 strictly displays populated Lines 2–6 in original order."""
        return [line for line in self.populated_lines if line.line_number >= 2]


class LookupResult(BaseModel):
    """Result returned by Item No. or partial Product Name search."""

    found: bool
    query: str = ""
    item_no: str = ""
    product: Optional[ProductRecord] = None
    matches: list[ProductRecord] = Field(default_factory=list)
    duplicate_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    source_name: str = ""


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ValidationIssue(BaseModel):
    """Single Excel workbook validation finding."""

    code: str
    severity: ValidationSeverity
    sheet: str
    item_no: str = ""
    row_number: Optional[int] = None
    message: str


class ExcelValidationReport(BaseModel):
    """Administrator-facing validation summary for a product worksheet."""

    ok: bool
    workbook_name: str = ""
    workbook_path: str = ""
    product_sheet: str = ""
    barcode_sheet: str = ""
    barcode_sheet_found: bool = False
    product_count: int = 0
    barcode_count: int = 0
    matched_barcode_count: int = 0
    missing_barcode_count: int = 0
    duplicate_item_nos: dict[str, list[int]] = Field(default_factory=dict)
    duplicate_barcodes: dict[str, list[str]] = Field(default_factory=dict)
    orphan_barcode_items: list[str] = Field(default_factory=list)
    formula_rows_detected: int = 0
    unresolved_formula_rows: int = 0
    issues: list[ValidationIssue] = Field(default_factory=list)
    loaded_at: Optional[datetime] = None
    error_message: Optional[str] = None

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == ValidationSeverity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == ValidationSeverity.WARNING)
