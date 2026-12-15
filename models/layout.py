"""Layout engine configuration and computed sticker layout coordinates."""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field

from config.constants import DEFAULT_HEADER_HEIGHT_MM, STICKER_HEIGHT_MM, STICKER_WIDTH_MM


class TextAlignment(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    JUSTIFY = "justify"


class LineOffset(BaseModel):
    """Per-line manual position and sizing override."""

    slot_index: int = Field(..., ge=0, le=5)
    dx_mm: float = Field(default=0.0, ge=-40.0, le=40.0)
    dy_mm: float = Field(default=0.0, ge=-40.0, le=40.0)
    font_height_mm: Optional[float] = Field(default=None, ge=2.0, le=30.0)
    font_width_scale: Optional[float] = Field(default=None, ge=0.35, le=2.0)


class LayoutConfig(BaseModel):
    """Configuration for the two-zone intelligent sticker layout engine."""

    sticker_width_mm: float = Field(default=STICKER_WIDTH_MM, gt=0)
    sticker_height_mm: float = Field(default=STICKER_HEIGHT_MM, gt=0)

    # Zone A (Line 1 coloured header) — fixed height across all products
    header_height_mm: float = Field(default=DEFAULT_HEADER_HEIGHT_MM, ge=8.0, le=28.0)
    header_margin_x_mm: float = Field(default=3.0, ge=0.5, le=15.0)
    header_margin_y_mm: float = Field(default=1.8, ge=0.5, le=10.0)
    header_alignment: TextAlignment = TextAlignment.CENTER
    header_bold: bool = True

    # Zone B (Lines 2-6 remaining white area)
    body_margin_x_mm: float = Field(default=4.0, ge=0.5, le=15.0)
    body_margin_top_mm: float = Field(default=2.5, ge=0.5, le=15.0)
    body_margin_bottom_mm: float = Field(default=2.5, ge=0.5, le=15.0)
    line_spacing_mm: float = Field(default=1.8, ge=0.2, le=10.0)
    char_spacing_mm: float = Field(default=0.0, ge=-0.5, le=4.0)
    body_alignment: TextAlignment = TextAlignment.CENTER
    body_bold: bool = True

    # Typography and readability constraints
    font_family: str = Field(default="Arial")
    min_header_font_mm: float = Field(default=4.2, ge=2.0, le=15.0)
    max_header_font_mm: float = Field(default=11.5, ge=4.0, le=24.0)
    min_body_font_mm: float = Field(default=3.0, ge=2.0, le=12.0)
    max_body_font_mm: float = Field(default=10.5, ge=3.0, le=20.0)
    min_width_scale: float = Field(default=0.55, ge=0.35, le=1.0)
    max_width_scale: float = Field(default=1.15, ge=0.8, le=1.6)

    # Manual override controls
    is_locked: bool = False
    manual_override_active: bool = False
    manual_header_font_mm: Optional[float] = Field(default=None, ge=2.0, le=24.0)
    manual_header_width_scale: Optional[float] = Field(default=None, ge=0.35, le=2.0)
    manual_body_font_mm: Optional[float] = Field(default=None, ge=2.0, le=20.0)
    manual_body_width_scale: Optional[float] = Field(default=None, ge=0.35, le=2.0)
    line_offsets: dict[int, LineOffset] = Field(default_factory=dict)


class RenderedLineLayout(BaseModel):
    """Exact physical coordinates & typography for one rendered sticker line."""

    zone: Literal["header", "body"]
    slot_index: int
    source_line_number: int
    text: str
    box_x_mm: float
    box_y_mm: float
    box_width_mm: float
    box_height_mm: float
    text_x_mm: float
    text_y_mm: float
    font_height_mm: float
    font_width_scale: float
    char_spacing_mm: float
    measured_width_mm: float
    measured_height_mm: float
    alignment: TextAlignment
    text_color_hex: str
    bold: bool
    overflows: bool = False
    overflow_reason: Optional[str] = None


class StickerLayoutPlan(BaseModel):
    """Single source of truth used by both Live Preview and Physical Printing."""

    plan_no: str
    product_name: str
    sticker_code: str
    header_bg_hex: str
    header_colour_name: str
    header_colour_known: bool
    sticker_width_mm: float = STICKER_WIDTH_MM
    sticker_height_mm: float = STICKER_HEIGHT_MM
    header_height_mm: float
    body_top_mm: float
    body_height_mm: float
    populated_count: int
    font_family: str = "Arial"
    lines: list[RenderedLineLayout] = Field(default_factory=list)
    has_overflow: bool = False
    overflow_messages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    auto_fitted: bool = True
    is_locked: bool = False
