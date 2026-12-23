"""Application and Excel workbook configuration models."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field

from config.constants import (
    DEFAULT_PRODUCT_HEADERS,
    DEFAULT_PRODUCT_SHEET,
)
from models.auth import SecuritySettings
from models.layout import LayoutConfig
from models.printer import PrinterConfig


class ThemeMode(str, Enum):
    """Global application appearance mode (never affects sticker print colours)."""

    LIGHT = "light"
    DARK = "dark"
    AUTO = "auto"


class ExcelConfig(BaseModel):
    """Configuration for the single-worksheet Excel workbook data source."""

    model_config = ConfigDict(extra="ignore")

    workbook_path: str = ""
    product_sheet_name: str = DEFAULT_PRODUCT_SHEET
    has_header_row: bool = True
    product_column_mapping: dict[str, str] = Field(
        default_factory=lambda: dict(DEFAULT_PRODUCT_HEADERS)
    )
    enforce_unique_barcodes: bool = True
    last_successful_reload: str = ""


class AppSettings(BaseModel):
    """Complete persisted SmartLabel application configuration."""

    model_config = ConfigDict(extra="ignore")

    excel: ExcelConfig = Field(default_factory=ExcelConfig)
    printer: PrinterConfig = Field(default_factory=PrinterConfig)
    layout: LayoutConfig = Field(default_factory=LayoutConfig)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    shortcut_executable_path: str = ""
    shortcut_icon_path: str = ""
    theme_mode: ThemeMode = ThemeMode.AUTO
    warn_on_duplicate_item: bool = True
    auto_focus_search_input: bool = True
    clear_search_after_print: bool = False
