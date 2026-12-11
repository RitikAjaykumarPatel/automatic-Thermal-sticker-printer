"""SQLite-backed print history service."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from database.sqlite_db import SQLiteDatabase
from models.print_job import PrintHistoryEntry, PrintStatus


class PrintHistoryService:
    """Records and queries sticker print jobs in SQLite."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def record_job(self, entry: PrintHistoryEntry) -> PrintHistoryEntry:
        printed_str = entry.printed_at.isoformat(timespec="seconds")
        with self._db.connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO print_history (
                    plan_no, product_name, sticker_code, quantity,
                    printed_at, printer_name, data_source, status,
                    error_details, backend_used
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.plan_no,
                    entry.product_name,
                    entry.sticker_code,
                    entry.quantity,
                    printed_str,
                    entry.printer_name,
                    entry.data_source,
                    entry.status.value,
                    entry.error_details,
                    entry.backend_used,
                ),
            )
            entry.id = int(cursor.lastrowid)
        return entry

    def query_history(
        self,
        search_text: str = "",
        status_filter: Optional[PrintStatus] = None,
        source_filter: str = "",
        limit: int = 300,
    ) -> list[PrintHistoryEntry]:
        clauses: list[str] = []
        params: list[object] = []

        if search_text.strip():
            like = f"%{search_text.strip()}%"
            clauses.append("(plan_no LIKE ? OR product_name LIKE ? OR sticker_code LIKE ? OR printer_name LIKE ?)")
            params.extend([like, like, like, like])

        if status_filter is not None:
            clauses.append("status = ?")
            params.append(status_filter.value)

        if source_filter.strip() and source_filter != "All":
            clauses.append("data_source = ?")
            params.append(source_filter.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT id, plan_no, product_name, sticker_code, quantity,
                   printed_at, printer_name, data_source, status,
                   error_details, backend_used
            FROM print_history
            {where_sql}
            ORDER BY id DESC
            LIMIT ?
        """
        params.append(limit)

        with self._db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [
            PrintHistoryEntry(
                id=row["id"],
                plan_no=row["plan_no"],
                product_name=row["product_name"],
                sticker_code=row["sticker_code"],
                quantity=row["quantity"],
                printed_at=datetime.fromisoformat(row["printed_at"]),
                printer_name=row["printer_name"],
                data_source=row["data_source"],
                status=PrintStatus(row["status"]),
                error_details=row["error_details"],
                backend_used=row["backend_used"],
            )
            for row in rows
        ]

    def get_by_id(self, job_id: int) -> Optional[PrintHistoryEntry]:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT id, plan_no, product_name, sticker_code, quantity,
                       printed_at, printer_name, data_source, status,
                       error_details, backend_used
                FROM print_history
                WHERE id = ?
                """,
                (job_id,),
            ).fetchone()
        if not row:
            return None
        return PrintHistoryEntry(
            id=row["id"],
            plan_no=row["plan_no"],
            product_name=row["product_name"],
            sticker_code=row["sticker_code"],
            quantity=row["quantity"],
            printed_at=datetime.fromisoformat(row["printed_at"]),
            printer_name=row["printer_name"],
            data_source=row["data_source"],
            status=PrintStatus(row["status"]),
            error_details=row["error_details"],
            backend_used=row["backend_used"],
        )

    def clear_history(self) -> int:
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM print_history")
            return cursor.rowcount
