"""SQLite persistence layer for SmartLabel settings, Colour Master, and print history."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional

from config.constants import DEFAULT_COLOUR_MASTER, get_runtime_data_dir


class SQLiteDatabase:
    """Manages SQLite schema initialization and safe transactional queries."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path else (get_runtime_data_dir() / "smartlabel.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize_schema(self) -> None:
        with self.connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS colour_master (
                    sticker_code TEXT PRIMARY KEY,
                    colour_name TEXT NOT NULL,
                    hex_code TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS print_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_no TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    sticker_code TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    printed_at TEXT NOT NULL,
                    printer_name TEXT NOT NULL,
                    data_source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_details TEXT,
                    backend_used TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_print_history_plan_no
                    ON print_history (plan_no);
                CREATE INDEX IF NOT EXISTS idx_print_history_printed_at
                    ON print_history (printed_at DESC);
                CREATE INDEX IF NOT EXISTS idx_print_history_status
                    ON print_history (status);
                """
            )
            count = conn.execute("SELECT COUNT(*) FROM colour_master").fetchone()[0]
            if count == 0:
                now = datetime.now().isoformat(timespec="seconds")
                conn.executemany(
                    """
                    INSERT INTO colour_master (sticker_code, colour_name, hex_code, is_active, updated_at)
                    VALUES (?, ?, ?, 1, ?)
                    """,
                    [
                        (item["sticker_code"], item["colour_name"], item["hex_code"], now)
                        for item in DEFAULT_COLOUR_MASTER
                    ],
                )

    def get_setting(self, key: str) -> Optional[str]:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT value_json FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value_json"]) if row else None

    def set_setting(self, key: str, value_json: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, value_json, now),
            )
