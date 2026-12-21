"""Tests for TSPL2 three-zone generation, printer validation, and SQLite v1->v2 migration."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from config.logging_config import redact_secrets
from database.sqlite_db import SQLiteDatabase
from models.exceptions import InvalidQuantityError, PrinterNotFoundError
from models.layout import BarcodeConfig, LayoutConfig
from models.print_job import PrintHistoryEntry, PrintStatus
from models.printer import MediaSensorType, PrinterConfig
from models.product import ProductRecord, StickerLine
from printer.printer_manager import PrinterManager
from printer.tsc_printer import TSCPrinter
from services.layout_service import LayoutService
from services.print_history_service import PrintHistoryService


def test_tspl_three_zone_payload_and_simulation_print() -> None:
    product = ProductRecord(
        item_no="01291",
        product_name="Cotton Shirt",
        barcode_no="8901234501290",
        barcode_from_master=True,
        barcode_status="valid",
        raw_lines=["PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None],
        populated_lines=[
            StickerLine(line_number=1, text="PREMIUM COTTON"),
            StickerLine(line_number=2, text="SIZE XL"),
            StickerLine(line_number=3, text="NAVY BLUE"),
        ],
    )
    plan = LayoutService().compute_layout(product, LayoutConfig(barcode=BarcodeConfig(enabled=True)))

    tsc = TSCPrinter()
    cfg = PrinterConfig(
        printer_name="",
        dpi=203,
        sensor_type=MediaSensorType.BLACK_MARK,
        black_mark_mm=3.0,
        speed=5,
        darkness=10,
        simulate_if_no_printer=True,
    )
    raw_bytes, summary = tsc.build_tspl_payload(plan, quantity=10, config=cfg)
    assert "SIZE 100 mm,60 mm" in summary
    assert "BLINE 3 mm,0 mm" in summary
    assert "SPEED 5" in summary
    assert "DENSITY 10" in summary
    assert "PRINT 10,1" in summary
    assert b"BITMAP 0,0," in raw_bytes

    vector_diag = tsc.build_tspl_vector_preview(plan, 1, cfg)
    assert "Zone 3 Barcode" in vector_diag
    assert "8901234501290" in vector_diag

    mgr = PrinterManager(tsc_printer=tsc)
    result = mgr.print_sticker(plan, quantity=10, config=cfg)
    assert result.success
    assert result.quantity == 10


def test_quantity_and_printer_validation() -> None:
    mgr = PrinterManager()
    with pytest.raises(InvalidQuantityError):
        mgr.validate_before_print(0, PrinterConfig(simulate_if_no_printer=True))
    with pytest.raises(PrinterNotFoundError):
        mgr.validate_before_print(5, PrinterConfig(printer_name="", simulate_if_no_printer=False))


def test_print_history_persistence_and_search(temp_db: SQLiteDatabase) -> None:
    hist = PrintHistoryService(temp_db)
    hist.record_job(
        PrintHistoryEntry(
            item_no="01291",
            product_name="Cotton Shirt",
            barcode_no="8901234501290",
            quantity=10,
            printed_at=datetime(2026, 12, 21, 10, 30, 0),
            printer_name="TSC TTP-244 Pro",
            data_source="Excel",
            status=PrintStatus.SUCCESS,
        )
    )
    hist.record_job(
        PrintHistoryEntry(
            item_no="01399",
            product_name="Formal Shirt",
            barcode_no="",
            quantity=5,
            printed_at=datetime(2026, 12, 21, 10, 35, 0),
            printer_name="TSC TTP-244 Pro",
            data_source="Excel",
            status=PrintStatus.FAILED,
            error_details="Printer disconnected",
        )
    )

    # Re-open same DB simulating app restart
    reopened = SQLiteDatabase(db_path=temp_db.db_path)
    hist2 = PrintHistoryService(reopened)
    assert len(hist2.query_history()) == 2
    assert len(hist2.query_history(search_text="8901234501290")) == 1
    assert len(hist2.query_history(status_filter=PrintStatus.FAILED)) == 1


def test_legacy_v1_database_migration_preserves_plan_no(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy_v1.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE print_history (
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
        )
        """
    )
    conn.execute(
        """
        INSERT INTO print_history (plan_no, product_name, sticker_code, quantity, printed_at, printer_name, data_source, status)
        VALUES ('00881', 'Legacy Shirt', '01', 4, '2026-01-10T09:00:00', 'TSC TTP-244 Pro', 'Excel', 'SUCCESS')
        """
    )
    conn.commit()
    conn.close()

    migrated = SQLiteDatabase(db_path=db_path)
    rows = PrintHistoryService(migrated).query_history()
    assert len(rows) == 1
    assert rows[0].item_no == "00881"
    assert rows[0].legacy_plan_no == "00881"
    assert rows[0].product_name == "Legacy Shirt"


def test_log_secret_redaction() -> None:
    raw = "Connecting with Authorization: Bearer super_secret_token_123 password=my_pass"
    cleaned = redact_secrets(raw)
    assert "super_secret_token_123" not in cleaned
    assert "my_pass" not in cleaned
    assert "[REDACTED]" in cleaned
