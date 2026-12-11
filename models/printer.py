"""Printer configuration and status models."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from config.constants import DEFAULT_GAP_MM, STICKER_HEIGHT_MM, STICKER_WIDTH_MM


class PrinterBackend(str, Enum):
    AUTO = "auto"
    TSPL = "tspl"
    WINDOWS_DRIVER = "windows_driver"


class MediaSensorType(str, Enum):
    GAP = "gap"
    BLACK_MARK = "black_mark"
    CONTINUOUS = "continuous"


class MonochromePrintMode(str, Enum):
    PREPRINTED_HEADER = "preprinted_header"
    FULL_THERMAL_WITH_BANNER = "full_thermal_with_banner"


class PrinterConfig(BaseModel):
    """Persisted printer settings for TSC and Windows driver fallback."""

    printer_name: str = Field(default="")
    backend: PrinterBackend = PrinterBackend.AUTO
    dpi: int = Field(default=203)
    label_width_mm: float = Field(default=STICKER_WIDTH_MM, gt=0)
    label_height_mm: float = Field(default=STICKER_HEIGHT_MM, gt=0)
    gap_mm: float = Field(default=DEFAULT_GAP_MM, ge=0.0, le=20.0)
    black_mark_mm: float = Field(default=2.0, ge=0.0, le=20.0)
    sensor_type: MediaSensorType = MediaSensorType.GAP
    speed: int = Field(default=4, ge=1, le=14)
    darkness: int = Field(default=8, ge=0, le=15)
    offset_x_mm: float = Field(default=0.0, ge=-20.0, le=20.0)
    offset_y_mm: float = Field(default=0.0, ge=-20.0, le=20.0)
    monochrome_mode: MonochromePrintMode = MonochromePrintMode.PREPRINTED_HEADER
    confirm_before_print: bool = True
    simulate_if_no_printer: bool = False


class PrinterInfo(BaseModel):
    """Detected Windows printer details."""

    name: str
    port: str = ""
    driver_name: str = ""
    status_text: str = "Unknown"
    is_online: bool = True
    is_default: bool = False
    likely_tsc: bool = False


class PrintExecutionResult(BaseModel):
    """Outcome of a physical or driver print submission."""

    success: bool
    printer_name: str
    backend_used: str
    quantity: int
    message: str
    tspl_preview: Optional[str] = None
    error_details: Optional[str] = None
