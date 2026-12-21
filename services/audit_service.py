"""SQLite-backed administrator audit log service (never logs secrets)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from config.logging_config import redact_secrets
from database.sqlite_db import SQLiteDatabase
from models.auth import AuditLogEntry


class AuditService:
    """Records and queries administrator configuration and security events."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def record(
        self,
        action: str,
        setting_name: str = "",
        previous_value: str = "",
        new_value: str = "",
        details: str = "",
        role: str = "admin",
    ) -> AuditLogEntry:
        entry = AuditLogEntry(
            timestamp=datetime.now(),
            role=role,
            action=redact_secrets(action),
            setting_name=redact_secrets(setting_name),
            previous_value=redact_secrets(previous_value),
            new_value=redact_secrets(new_value),
            details=redact_secrets(details),
        )
        ts_str = entry.timestamp.isoformat(timespec="seconds")
        with self._db.connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO audit_log (
                    timestamp, role, action, setting_name, previous_value, new_value, details
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ts_str,
                    entry.role,
                    entry.action,
                    entry.setting_name,
                    entry.previous_value,
                    entry.new_value,
                    entry.details,
                ),
            )
            entry.id = int(cursor.lastrowid)
        return entry

    def query_logs(self, search_text: str = "", limit: int = 300) -> list[AuditLogEntry]:
        params: list[object] = []
        where_sql = ""
        if search_text.strip():
            like = f"%{search_text.strip()}%"
            where_sql = (
                "WHERE action LIKE ? OR setting_name LIKE ? OR details LIKE ? "
                "OR previous_value LIKE ? OR new_value LIKE ?"
            )
            params.extend([like, like, like, like, like])
        params.append(limit)

        with self._db.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT id, timestamp, role, action, setting_name, previous_value, new_value, details
                FROM audit_log
                {where_sql}
                ORDER BY id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()

        return [
            AuditLogEntry(
                id=row["id"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
                role=row["role"],
                action=row["action"],
                setting_name=row["setting_name"],
                previous_value=row["previous_value"],
                new_value=row["new_value"],
                details=row["details"],
            )
            for row in rows
        ]
