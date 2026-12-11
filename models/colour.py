"""Sticker Colour Master domain model."""

from __future__ import annotations

import re

from pydantic import BaseModel, Field, field_validator

_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def compute_contrast_text_hex(bg_hex: str) -> str:
    """Return '#FFFFFF' or '#111827' based on WCAG relative luminance of background colour."""
    cleaned = bg_hex.lstrip("#")
    if len(cleaned) != 6:
        return "#FFFFFF"
    r = int(cleaned[0:2], 16) / 255.0
    g = int(cleaned[2:4], 16) / 255.0
    b = int(cleaned[4:6], 16) / 255.0

    def linearize(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    luminance = 0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b)
    return "#111827" if luminance > 0.42 else "#FFFFFF"


class ColourMapping(BaseModel):
    """Maps a Sticker Code (preserving leading zeros) to a display colour."""

    sticker_code: str = Field(..., min_length=1, max_length=32)
    colour_name: str = Field(..., min_length=1, max_length=64)
    hex_code: str = Field(..., min_length=7, max_length=7)
    is_active: bool = True

    @field_validator("sticker_code", "colour_name", mode="before")
    @classmethod
    def strip_text(cls, v: object) -> str:
        return str(v).strip() if v is not None else ""

    @field_validator("hex_code", mode="before")
    @classmethod
    def validate_hex(cls, v: object) -> str:
        text = str(v).strip().upper() if v is not None else ""
        if not text.startswith("#"):
            text = f"#{text}"
        if not _HEX_RE.match(text):
            raise ValueError(f"Invalid hex colour code: {v!r}. Expected format #RRGGBB.")
        return text

    @property
    def contrast_text_hex(self) -> str:
        return compute_contrast_text_hex(self.hex_code)


class ColourResolution(BaseModel):
    """Resolved colour details for a given Sticker Code."""

    sticker_code: str
    found: bool
    colour_name: str
    hex_code: str
    contrast_text_hex: str
    warning_message: str | None = None
