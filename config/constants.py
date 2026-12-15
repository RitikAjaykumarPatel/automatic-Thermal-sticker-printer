"""Application constants and default configuration values for SmartLabel."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "SmartLabel"
APP_VERSION = "1.0.0"
APP_SUBTITLE = "ERP-Ready Intelligent Thermal Sticker Printing"
APP_USER_MODEL_ID = "SmartLabel.ThermalStickerPrinter.1"

# Fixed physical sticker dimensions (Landscape)
STICKER_WIDTH_MM = 100.0
STICKER_HEIGHT_MM = 60.0
DEFAULT_HEADER_HEIGHT_MM = 16.0
DEFAULT_GAP_MM = 2.0

# Logical Excel columns (1-indexed defaults)
LOGICAL_FIELDS = (
    "plan_no",
    "product_name",
    "sticker_code",
    "line_1",
    "line_2",
    "line_3",
    "line_4",
    "line_5",
    "line_6",
)

DEFAULT_COLUMN_HEADERS = {
    "plan_no": "Plan No.",
    "product_name": "Product Name",
    "sticker_code": "Sticker Code",
    "line_1": "Line 1",
    "line_2": "Line 2",
    "line_3": "Line 3",
    "line_4": "Line 4",
    "line_5": "Line 5",
    "line_6": "Line 6",
}

DEFAULT_COLOUR_MASTER = [
    {"sticker_code": "01", "colour_name": "Red", "hex_code": "#D92D35"},
    {"sticker_code": "02", "colour_name": "Blue", "hex_code": "#2563EB"},
    {"sticker_code": "03", "colour_name": "Green", "hex_code": "#16A34A"},
    {"sticker_code": "04", "colour_name": "Black", "hex_code": "#000000"},
    {"sticker_code": "05", "colour_name": "Yellow", "hex_code": "#FACC15"},
]

UNKNOWN_COLOUR_HEX = "#64748B"  # Neutral slate used only as visual warning indicator
UNKNOWN_COLOUR_NAME = "Unknown"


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
