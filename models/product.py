"""Product and lookup domain models."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field, field_validator


class StickerLine(BaseModel):
    """Represents a single populated sticker line preserving its original slot (1..6)."""

    line_number: int = Field(..., ge=1, le=6)
    text: str = Field(..., min_length=1)


class ProductRecord(BaseModel):
    """Normalized product record retrieved from Excel or ERP."""

    plan_no: str = Field(..., min_length=1)
    product_name: str = Field(default="")
    sticker_code: str = Field(default="")
    raw_lines: list[Optional[str]] = Field(default_factory=lambda: [None] * 6)
    populated_lines: list[StickerLine] = Field(default_factory=list)
    source_name: str = Field(default="Excel")
    row_number: Optional[int] = None
    warnings: list[str] = Field(default_factory=list)

    @field_validator("plan_no", mode="before")
    @classmethod
    def normalize_plan_no(cls, v: object) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @field_validator("product_name", "sticker_code", mode="before")
    @classmethod
    def normalize_str(cls, v: object) -> str:
        if v is None:
            return ""
        return str(v).strip()

    @property
    def populated_count(self) -> int:
        return len(self.populated_lines)

    @property
    def line_1(self) -> Optional[StickerLine]:
        return self.populated_lines[0] if self.populated_lines else None

    @property
    def lower_lines(self) -> list[StickerLine]:
        return self.populated_lines[1:] if len(self.populated_lines) > 1 else []


class LookupResult(BaseModel):
    """Result returned by product lookup across any data source."""

    found: bool
    plan_no: str
    product: Optional[ProductRecord] = None
    duplicate_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    source_name: str = ""
