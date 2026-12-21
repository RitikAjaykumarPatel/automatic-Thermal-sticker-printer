"""Application constants and default configuration values for SmartLabel."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "SmartLabel"
APP_VERSION = "2.0.0"
APP_SUBTITLE = "Industrial Thermal Sticker Printing Suite"
APP_USER_MODEL_ID = "SmartLabel.ThermalStickerPrinter.2"

# Fixed physical sticker dimensions (Landscape, monochrome black-on-white)
STICKER_WIDTH_MM = 100.0
STICKER_HEIGHT_MM = 60.0
DEFAULT_HEADER_HEIGHT_MM = 15.0
DEFAULT_GAP_MM = 2.0

# Safe physical barcode thresholds for 203 DPI TSC thermal printers
MIN_SAFE_MODULE_WIDTH_MM = 0.25  # ~2 dots at 203 DPI
MIN_SAFE_QUIET_ZONE_MM = 1.5
MIN_SAFE_BARCODE_HEIGHT_MM = 8.0

# Default two-worksheet Excel structure
DEFAULT_PRODUCT_SHEET = "Product Master"
DEFAULT_BARCODE_SHEET = "Barcode Master"

PRODUCT_LOGICAL_FIELDS = (
    "item_no",
    "product_name",
    "line_1",
    "line_2",
    "line_3",
    "line_4",
    "line_5",
    "line_6",
    "barcode_no",
)

DEFAULT_PRODUCT_HEADERS = {
    "item_no": "Item No.",
    "product_name": "Product Name",
    "line_1": "Line 1",
    "line_2": "Line 2",
    "line_3": "Line 3",
    "line_4": "Line 4",
    "line_5": "Line 5",
    "line_6": "Line 6",
    "barcode_no": "Barcode No.",
}

BARCODE_LOGICAL_FIELDS = (
    "item_no",
    "product_name",
    "barcode_no",
)

DEFAULT_BARCODE_HEADERS = {
    "item_no": "Item No.",
    "product_name": "Product Name",
    "barcode_no": "Barcode No.",
}


def get_project_root() -> Path:
    """Return the root directory of the application (supports PyInstaller frozen builds)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_app_icon_path() -> Path:
    """Return the expected path to the application .ico file."""
    return get_project_root() / "assets" / "smartlabel.ico"


def get_runtime_data_dir() -> Path:
    """Return writable directory for SQLite DB, local settings, and diagnostic logs."""
    override = os.environ.get("SMARTLABEL_DATA_DIR")
    if override:
        path = Path(override)
    elif os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        path = Path(local_app_data) / APP_NAME
    else:
        path = Path.home() / f".{APP_NAME.lower()}"
    path.mkdir(parents=True, exist_ok=True)
    return path
