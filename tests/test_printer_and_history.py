"""Tests for TSPL2 generation, printer validation, and SQLite print history."""

from __future__ import annotations

import logging
from datetime import datetime

import pytest

from config.logging_config import redact_secrets
from database.sqlite_db import SQLiteDatabase
from models.exceptions import InvalidQuantityError, PrinterNotFoundError
from models.layout import LayoutConfig
from models.print_job import PrintHistoryEntry, PrintStatus
from models.printer import MediaSensorType, MonochromePrintMode, PrinterConfig
from models.product import ProductRecord, StickerLine
from printer.printer_manager import PrinterManager
from printer.tsc_printer import TSCPrinter
from services.colour_service import ColourService
from services.layout_service import LayoutService
from services.print_history_service import PrintHistoryService


def test_tspl_command_generation_and_simulation_print(temp_db: SQLiteDatabase) -> None:
    colour = ColourService(temp_db).resolve_colour("01")
    product = ProductRecord(
        plan_no="01291",
        product_name="Cotton Shirt",
        sticker_code="01",
        raw_lines=["PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None],
        populated_lines=[
            StickerLine(line_number=1, text="PREMIUM COTTON"),
            StickerLine(line_number=2, text="SIZE XL"),
            StickerLine(line_number=3, text="NAVY BLUE"),
        ],
    )
    plan = LayoutService().compute_layout(product, colour, LayoutConfig())

    tsc = TSCPrinter()
    cfg = PrinterConfig(
        printer_name="",
        dpi=203,
        sensor_type=MediaSensorType.BLACK_MARK,
        black_mark_mm=3.0,
        speed=5,
        darkness=10,
        monochrome_mode=MonochromePrintMode.FULL_THERMAL_WITH_BANNER,
        simulate_if_no_printer=True,
    )
    raw_bytes, summary = tsc.build_tspl_payload(plan, quantity=10, config=cfg)
    assert "SIZE 100 mm,60 mm" in summary
    assert "BLINE 3 mm,0 mm" in summary
    assert "SPEED 5" in summary
    assert "DENSITY 10" in summary
    assert "PRINT 10,1" in summary
    assert b"BITMAP 0,0," in raw_bytes

    mgr = PrinterManager(tsc_printer=tsc)
    result = mgr.print_sticker(plan, quantity=10, config=cfg)
    assert result.success
    assert result.quantity == 10


def test_quantity_and_printer_validation(temp_db: SQLiteDatabase) -> None:
    mgr = PrinterManager()
    with pytest.raises(InvalidQuantityError):
        mgr.validate_before_print(0, PrinterConfig(simulate_if_no_printer=True))
    with pytest.raises(PrinterNotFoundError):
        mgr.validate_before_print(5, PrinterConfig(printer_name="", simulate_if_no_printer=False))


def test_print_history_record_search_and_filter(temp_db: SQLiteDatabase) -> None:
    hist = PrintHistoryService(temp_db)
    hist.record_job(
        PrintHistoryEntry(
            plan_no="01291",
            product_name="Cotton Shirt",
            sticker_code="01",
            quantity=10,
            printed_at=datetime(2026, 12, 11, 10, 30, 0),
            printer_name="TSC TE244",
            data_source="Excel",
            status=PrintStatus.SUCCESS,
        )
    )
    hist.record_job(
        PrintHistoryEntry(
            plan_no="01399",
            product_name="Formal Shirt",
            sticker_code="02",
            quantity=5,
            printed_at=datetime(2026, 12, 11, 10, 35, 0),
            printer_name="TSC TE244",
            data_source="Excel",
            status=PrintStatus.FAILED,
            error_details="Printer offline",
        )
    )

    all_rows = hist.query_history()
    assert len(all_rows) == 2
    assert len(hist.query_history(search_text="01291")) == 1
    assert len(hist.query_history(status_filter=PrintStatus.FAILED)) == 1


def test_log_secret_redaction() -> None:
    raw = "Connecting with Authorization: Bearer super_secret_token_123 password=my_pass"
    cleaned = redact_secrets(raw)
    assert "super_secret_token_123" not in cleaned
    assert "my_pass" not in cleaned
    assert "[REDACTED]" in cleaned
