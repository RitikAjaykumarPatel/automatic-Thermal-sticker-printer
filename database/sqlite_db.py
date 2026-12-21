"""SQLite persistence layer with safe migrations for SmartLabel v2."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional
from datetime import datetime

from config.constants import get_runtime_data_dir


class SQLiteDatabase:
    """Manages SQLite schema initialization, v1->v2 migrations, and safe transactions."""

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

                CREATE TABLE IF NOT EXISTS admin_auth (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    role TEXT NOT NULL,
                    action TEXT NOT NULL,
                    setting_name TEXT NOT NULL DEFAULT '',
                    previous_value TEXT NOT NULL DEFAULT '',
                    new_value TEXT NOT NULL DEFAULT '',
                    details TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS idx_audit_log_timestamp
                    ON audit_log (timestamp DESC);

                CREATE TABLE IF NOT EXISTS print_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item_no TEXT NOT NULL,
                    product_name TEXT NOT NULL,
                    barcode_no TEXT NOT NULL DEFAULT '',
                    quantity INTEGER NOT NULL,
                    printed_at TEXT NOT NULL,
                    printer_name TEXT NOT NULL,
                    data_source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error_details TEXT,
                    backend_used TEXT,
                    legacy_plan_no TEXT
                );
                """
            )
            self._migrate_legacy_print_history(conn)
            conn.executescript(
                """
                CREATE INDEX IF NOT EXISTS idx_print_history_item_no
                    ON print_history (item_no);
                CREATE INDEX IF NOT EXISTS idx_print_history_printed_at
                    ON print_history (printed_at DESC);
                CREATE INDEX IF NOT EXISTS idx_print_history_status
                    ON print_history (status);
                """
            )

    @staticmethod
    def _migrate_legacy_print_history(conn: sqlite3.Connection) -> None:
        """Non-destructively migrate v1 print_history (plan_no/sticker_code) to v2."""
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(print_history)").fetchall()
        }
        if "item_no" not in cols:
            conn.execute("ALTER TABLE print_history ADD COLUMN item_no TEXT NOT NULL DEFAULT ''")
        if "barcode_no" not in cols:
            conn.execute("ALTER TABLE print_history ADD COLUMN barcode_no TEXT NOT NULL DEFAULT ''")
        if "legacy_plan_no" not in cols:
            conn.execute("ALTER TABLE print_history ADD COLUMN legacy_plan_no TEXT")

        if "plan_no" in cols:
            conn.execute(
                """
                UPDATE print_history
                SET item_no = plan_no,
                    legacy_plan_no = COALESCE(legacy_plan_no, plan_no)
                WHERE item_no = '' AND plan_no IS NOT NULL
                """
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
