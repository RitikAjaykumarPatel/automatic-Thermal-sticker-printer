"""Colour Master management and Sticker Code resolution service."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from config.constants import UNKNOWN_COLOUR_HEX, UNKNOWN_COLOUR_NAME
from database.sqlite_db import SQLiteDatabase
from models.colour import ColourMapping, ColourResolution, compute_contrast_text_hex


class ColourService:
    """Manages Sticker Code to Header Colour mappings stored in SQLite."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def list_colours(self, active_only: bool = False) -> list[ColourMapping]:
        query = "SELECT sticker_code, colour_name, hex_code, is_active FROM colour_master"
        if active_only:
            query += " WHERE is_active = 1"
        query += " ORDER BY sticker_code ASC"

        with self._db.connection() as conn:
            rows = conn.execute(query).fetchall()
        return [
            ColourMapping(
                sticker_code=row["sticker_code"],
                colour_name=row["colour_name"],
                hex_code=row["hex_code"],
                is_active=bool(row["is_active"]),
            )
            for row in rows
        ]

    def get_by_code(self, sticker_code: str) -> Optional[ColourMapping]:
        code = (sticker_code or "").strip()
        if not code:
            return None
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT sticker_code, colour_name, hex_code, is_active
                FROM colour_master
                WHERE sticker_code = ?
                """,
                (code,),
            ).fetchone()
        if not row:
            return None
        return ColourMapping(
            sticker_code=row["sticker_code"],
            colour_name=row["colour_name"],
            hex_code=row["hex_code"],
            is_active=bool(row["is_active"]),
        )

    def upsert_colour(self, mapping: ColourMapping) -> ColourMapping:
        validated = ColourMapping.model_validate(mapping.model_dump())
        now = datetime.now().isoformat(timespec="seconds")
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO colour_master (sticker_code, colour_name, hex_code, is_active, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(sticker_code) DO UPDATE SET
                    colour_name = excluded.colour_name,
                    hex_code = excluded.hex_code,
                    is_active = excluded.is_active,
                    updated_at = excluded.updated_at
                """,
                (
                    validated.sticker_code,
                    validated.colour_name,
                    validated.hex_code,
                    1 if validated.is_active else 0,
                    now,
                ),
            )
        return validated

    def delete_colour(self, sticker_code: str) -> bool:
        code = (sticker_code or "").strip()
        if not code:
            return False
        with self._db.connection() as conn:
            cursor = conn.execute(
                "DELETE FROM colour_master WHERE sticker_code = ?",
                (code,),
            )
            return cursor.rowcount > 0

    def resolve_colour(self, sticker_code: str) -> ColourResolution:
        """Resolve Sticker Code to colour; never silently invent a colour if unknown."""
        code = (sticker_code or "").strip()
        if not code:
            return ColourResolution(
                sticker_code="",
                found=False,
                colour_name=UNKNOWN_COLOUR_NAME,
                hex_code=UNKNOWN_COLOUR_HEX,
                contrast_text_hex=compute_contrast_text_hex(UNKNOWN_COLOUR_HEX),
                warning_message="Sticker Code is missing on this product record.",
            )

        mapping = self.get_by_code(code)
        if not mapping or not mapping.is_active:
            return ColourResolution(
                sticker_code=code,
                found=False,
                colour_name=UNKNOWN_COLOUR_NAME,
                hex_code=UNKNOWN_COLOUR_HEX,
                contrast_text_hex=compute_contrast_text_hex(UNKNOWN_COLOUR_HEX),
                warning_message=(
                    f"Unknown Sticker Code '{code}'. Add it in Colour Master before printing."
                ),
            )

        return ColourResolution(
            sticker_code=mapping.sticker_code,
            found=True,
            colour_name=mapping.colour_name,
            hex_code=mapping.hex_code,
            contrast_text_hex=mapping.contrast_text_hex,
            warning_message=None,
        )
