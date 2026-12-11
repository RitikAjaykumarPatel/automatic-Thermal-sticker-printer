"""Configuration package."""

from config.constants import APP_NAME, APP_VERSION, STICKER_HEIGHT_MM, STICKER_WIDTH_MM
from config.logging_config import setup_logging

__all__ = [
    "APP_NAME",
    "APP_VERSION",
    "STICKER_HEIGHT_MM",
    "STICKER_WIDTH_MM",
    "setup_logging",
]
