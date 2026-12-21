"""SQLite-backed print history service for SmartLabel v2."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from database.sqlite_db import SQLiteDatabase
from models.print_job import PrintHistoryEntry, PrintStatus


class PrintHistoryService:
    """Records and queries sticker print jobs in SQLite (never auto-reprints)."""

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def record_job(self, entry: PrintHistoryEntry) -> PrintHistoryEntry:
        printed_str = entry.printed_at.isoformat(timespec="seconds")
        with self._db.connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO print_history (
                    item_no, product_name, barcode_no, quantity,
                    printed_at, printer_name, data_source, status,
                    error_details, backend_used, legacy_plan_no
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.item_no,
                    entry.product_name,
                    entry.barcode_no,
                    entry.quantity,
                    printed_str,
                    entry.printer_name,
                    entry.data_source,
                    entry.status.value,
                    entry.error_details,
                    entry.backend_used,
                    entry.legacy_plan_no,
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
            clauses.append(
                "(item_no LIKE ? OR product_name LIKE ? OR barcode_no LIKE ? "
                "OR printer_name LIKE ? OR COALESCE(legacy_plan_no, '') LIKE ?)"
            )
            params.extend([like, like, like, like, like])

        if status_filter is not None:
            clauses.append("status = ?")
            params.append(status_filter.value)

        if source_filter.strip() and source_filter != "All":
            clauses.append("data_source = ?")
            params.append(source_filter.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT id, item_no, product_name, barcode_no, quantity,
                   printed_at, printer_name, data_source, status,
                   error_details, backend_used, legacy_plan_no
            FROM print_history
            {where_sql}
            ORDER BY id DESC
            LIMIT ?
        """
        params.append(limit)

        with self._db.connection() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [self._row_to_entry(row) for row in rows]

    def get_by_id(self, job_id: int) -> Optional[PrintHistoryEntry]:
        with self._db.connection() as conn:
            row = conn.execute(
                """
                SELECT id, item_no, product_name, barcode_no, quantity,
                       printed_at, printer_name, data_source, status,
                       error_details, backend_used, legacy_plan_no
                FROM print_history
                WHERE id = ?
                """,
                (job_id,),
            ).fetchone()
        return self._row_to_entry(row) if row else None

    @staticmethod
    def _row_to_entry(row: object) -> PrintHistoryEntry:
        return PrintHistoryEntry(
            id=row["id"],  # type: ignore[index]
            item_no=row["item_no"],  # type: ignore[index]
            product_name=row["product_name"],  # type: ignore[index]
            barcode_no=row["barcode_no"] or "",  # type: ignore[index]
            quantity=row["quantity"],  # type: ignore[index]
            printed_at=datetime.fromisoformat(row["printed_at"]),  # type: ignore[index]
            printer_name=row["printer_name"],  # type: ignore[index]
            data_source=row["data_source"],  # type: ignore[index]
            status=PrintStatus(row["status"]),  # type: ignore[index]
            error_details=row["error_details"],  # type: ignore[index]
            backend_used=row["backend_used"],  # type: ignore[index]
            legacy_plan_no=row["legacy_plan_no"],  # type: ignore[index]
        )

    def clear_history(self) -> int:
        with self._db.connection() as conn:
            cursor = conn.execute("DELETE FROM print_history")
            return cursor.rowcount
