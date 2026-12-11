"""Tests for Colour Master service."""

from __future__ import annotations

from database.sqlite_db import SQLiteDatabase
from models.colour import ColourMapping
from services.colour_service import ColourService


def test_default_colours_seeded_and_resolved(temp_db: SQLiteDatabase) -> None:
    svc = ColourService(temp_db)
    colours = svc.list_colours()
    assert len(colours) == 5

    res_01 = svc.resolve_colour("01")
    assert res_01.found
    assert res_01.colour_name == "Red"
    assert res_01.hex_code == "#D92D35"
    assert res_01.contrast_text_hex == "#FFFFFF"

    # Yellow uses dark contrast text
    res_05 = svc.resolve_colour("05")
    assert res_05.found
    assert res_05.hex_code == "#FACC15"
    assert res_05.contrast_text_hex == "#111827"


def test_unknown_sticker_code_returns_warning(temp_db: SQLiteDatabase) -> None:
    svc = ColourService(temp_db)
    res = svc.resolve_colour("99")
    assert not res.found
    assert res.warning_message is not None
    assert "Unknown Sticker Code '99'" in res.warning_message


def test_upsert_and_delete_colour(temp_db: SQLiteDatabase) -> None:
    svc = ColourService(temp_db)
    svc.upsert_colour(ColourMapping(sticker_code="06", colour_name="Purple", hex_code="#7C3AED"))
    found = svc.resolve_colour("06")
    assert found.found
    assert found.colour_name == "Purple"
    assert svc.delete_colour("06")
    assert not svc.resolve_colour("06").found
