"""Three-zone sticker layout engine configuration and computed coordinates."""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from config.constants import DEFAULT_HEADER_HEIGHT_MM, STICKER_HEIGHT_MM, STICKER_WIDTH_MM


class TextAlignment(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    JUSTIFY = "justify"


class VerticalAlignment(str, Enum):
    TOP = "top"
    CENTER = "center"
    BOTTOM = "bottom"


class BarcodeFormat(str, Enum):
    CODE128 = "code128"
    CODE39 = "code39"
    UPCA = "upca"
    EAN13 = "ean13"
    QR = "qr"


class BarcodeRotation(int, Enum):
    DEG_0 = 0
    DEG_90_CCW = 90
    DEG_180 = 180
    DEG_90_CW = 270


def default_rotation_for_format(fmt: BarcodeFormat) -> BarcodeRotation:
    """Return default barcode rotation for the selected symbology.

    Admins may override this manually in Barcode Settings or Sticker Designer.
    """
    if fmt == BarcodeFormat.QR:
        return BarcodeRotation.DEG_0
    return BarcodeRotation.DEG_90_CCW


class BarcodePosition(str, Enum):
    RIGHT = "right"
    LEFT = "left"


class MissingBarcodePolicy(str, Enum):
    WARN_AND_PRINT_WITHOUT = "warn_skip"
    BLOCK_PRINT = "block"


class BarcodeConfig(BaseModel):
    """Administrator configuration for Zone 3 (company-assigned Barcode No.)."""

    model_config = ConfigDict(extra="ignore")

    enabled: bool = True
    format: BarcodeFormat = BarcodeFormat.CODE128
    rotation: BarcodeRotation = BarcodeRotation.DEG_90_CCW
    position: BarcodePosition = BarcodePosition.RIGHT
    zone_width_mm: float = Field(default=20.0, ge=8.0, le=45.0)
    gap_from_body_mm: float = Field(default=2.0, ge=0.5, le=12.0)
    margin_top_mm: float = Field(default=2.0, ge=0.5, le=10.0)
    margin_bottom_mm: float = Field(default=2.0, ge=0.5, le=10.0)
    margin_side_mm: float = Field(default=1.5, ge=0.5, le=10.0)
    quiet_zone_mm: float = Field(default=2.5, ge=1.0, le=10.0)
    barcode_length_mm: Optional[float] = Field(default=None, ge=10.0, le=90.0)
    barcode_thickness_mm: Optional[float] = Field(default=None, ge=6.0, le=40.0)
    module_width_mm: float = Field(default=0.25, ge=0.20, le=1.5)
    show_human_readable: bool = True
    missing_policy: MissingBarcodePolicy = MissingBarcodePolicy.WARN_AND_PRINT_WITHOUT


class LineOffset(BaseModel):
    """Per-line manual position and sizing override (0 = Line 1 header, 1..5 = Lines 2..6)."""

    slot_index: int = Field(..., ge=0, le=5)
    dx_mm: float = Field(default=0.0, ge=-40.0, le=40.0)
    dy_mm: float = Field(default=0.0, ge=-40.0, le=40.0)
    font_height_mm: Optional[float] = Field(default=None, ge=2.0, le=30.0)
    font_width_scale: Optional[float] = Field(default=None, ge=0.35, le=2.0)


class LayoutConfig(BaseModel):
    """Configuration for the monochrome three-zone intelligent sticker layout engine."""

    model_config = ConfigDict(extra="ignore")

    sticker_width_mm: float = Field(default=STICKER_WIDTH_MM, gt=0)
    sticker_height_mm: float = Field(default=STICKER_HEIGHT_MM, gt=0)

    # Zone 1 — Header Zone (Line 1, white background, black text, fixed height)
    header_height_mm: float = Field(default=DEFAULT_HEADER_HEIGHT_MM, ge=8.0, le=28.0)
    header_margin_x_mm: float = Field(default=3.0, ge=0.5, le=15.0)
    header_margin_y_mm: float = Field(default=1.8, ge=0.5, le=10.0)
    header_alignment: TextAlignment = TextAlignment.CENTER
    header_vertical_alignment: VerticalAlignment = VerticalAlignment.CENTER
    header_font_family: str = Field(default="Arial")
    header_bold: bool = True
    header_auto_fit: bool = True

    # Zone 2 — Main Content Zone (Lines 2–6, dynamic width based on Zone 3)
    body_margin_x_mm: float = Field(default=3.5, ge=0.5, le=15.0)
    body_margin_top_mm: float = Field(default=2.5, ge=0.5, le=15.0)
    body_margin_bottom_mm: float = Field(default=2.5, ge=0.5, le=15.0)
    line_spacing_mm: float = Field(default=1.8, ge=0.2, le=10.0)
    char_spacing_mm: float = Field(default=0.0, ge=-0.5, le=4.0)
    body_alignment: TextAlignment = TextAlignment.CENTER
    body_vertical_alignment: VerticalAlignment = VerticalAlignment.CENTER
    body_font_family: str = Field(default="Arial")
    body_bold: bool = True
    body_auto_fit: bool = True

    # Zone 3 — Barcode Zone
    barcode: BarcodeConfig = Field(default_factory=BarcodeConfig)

    # Shared typography & readability constraints
    font_family: str = Field(default="Arial")
    min_header_font_mm: float = Field(default=3.5, ge=2.0, le=15.0)
    max_header_font_mm: float = Field(default=11.5, ge=4.0, le=24.0)
    min_body_font_mm: float = Field(default=2.8, ge=2.0, le=12.0)
    max_body_font_mm: float = Field(default=10.5, ge=3.0, le=20.0)
    min_width_scale: float = Field(default=0.55, ge=0.35, le=1.0)
    max_width_scale: float = Field(default=1.15, ge=0.8, le=1.6)

    # General & manual override controls
    use_excel_formatting: bool = True
    preview_scale: float = Field(default=1.0, ge=0.5, le=2.5)
    is_locked: bool = False
    manual_override_active: bool = False
    manual_header_font_mm: Optional[float] = Field(default=None, ge=2.0, le=24.0)
    manual_header_width_scale: Optional[float] = Field(default=None, ge=0.35, le=2.0)
    manual_body_font_mm: Optional[float] = Field(default=None, ge=2.0, le=20.0)
    manual_body_width_scale: Optional[float] = Field(default=None, ge=0.35, le=2.0)
    line_offsets: dict[int, LineOffset] = Field(default_factory=dict)


class BarcodeLayoutZone(BaseModel):
    """Exact computed physical geometry for Zone 3."""

    active: bool
    data: str
    format: BarcodeFormat
    rotation: BarcodeRotation
    position: BarcodePosition
    zone_x_mm: float
    zone_y_mm: float
    zone_width_mm: float
    zone_height_mm: float
    draw_x_mm: float
    draw_y_mm: float
    draw_width_mm: float
    draw_height_mm: float
    quiet_zone_mm: float
    show_human_readable: bool
    module_width_mm: float
    fits_safely: bool = True
    warning: Optional[str] = None


class RenderedLineLayout(BaseModel):
    """Exact physical coordinates & typography for one rendered sticker line."""

    zone: Literal["header", "body"]
    slot_index: int
    source_line_number: int
    text: str
    font_family: str = "Arial"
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
    text_color_hex: str = "#000000"
    bold: bool = True
    italic: bool = False
    underline: bool = False
    overflows: bool = False
    overflow_reason: Optional[str] = None


class StickerLayoutPlan(BaseModel):
    """Single source of truth used by Designer Preview, Operator Preview, and Printing."""

    item_no: str
    product_name: str
    barcode_no: str = ""
    sticker_width_mm: float = STICKER_WIDTH_MM
    sticker_height_mm: float = STICKER_HEIGHT_MM

    # Zone 1 geometry
    header_x_mm: float = 0.0
    header_y_mm: float = 0.0
    header_width_mm: float = STICKER_WIDTH_MM
    header_height_mm: float = DEFAULT_HEADER_HEIGHT_MM

    # Zone 2 geometry
    body_x_mm: float = 0.0
    body_top_mm: float = DEFAULT_HEADER_HEIGHT_MM
    body_width_mm: float = STICKER_WIDTH_MM
    body_height_mm: float = STICKER_HEIGHT_MM - DEFAULT_HEADER_HEIGHT_MM

    # Zone 3 geometry (present only when barcode enabled & valid barcode data exists)
    barcode_zone: Optional[BarcodeLayoutZone] = None
    barcode_enabled_in_config: bool = False

    populated_count: int = 0
    font_family: str = "Arial"
    lines: list[RenderedLineLayout] = Field(default_factory=list)
    has_overflow: bool = False
    overflow_messages: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    auto_fitted: bool = True
    is_locked: bool = False
