"""Printer discovery, status checking, validation, and backend orchestration."""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtPrintSupport import QPrinterInfo

from models.exceptions import (
    InvalidQuantityError,
    PrinterError,
    PrinterNotFoundError,
    PrinterOfflineError,
)
from models.layout import StickerLayoutPlan
from models.printer import (
    PrintExecutionResult,
    PrinterBackend,
    PrinterConfig,
    PrinterInfo,
)
from printer.base_printer import BasePrinter
from printer.tsc_printer import TSCPrinter
from printer.windows_printer import WindowsDriverPrinter

logger = logging.getLogger("smartlabel.printer.manager")

_STATUS_FLAGS = {
    0x00000001: "Paused",
    0x00000002: "Error",
    0x00000004: "Pending Deletion",
    0x00000008: "Paper Jam",
    0x00000010: "Paper Out",
    0x00000020: "Manual Feed",
    0x00000040: "Paper Problem",
    0x00000080: "Offline",
    0x00000400: "Printing",
    0x00000800: "Output Bin Full",
    0x00001000: "Not Available",
    0x00020000: "Door Open",
    0x00200000: "User Intervention Required",
}

_OFFLINE_MASK = 0x00000080 | 0x00000002 | 0x00000008 | 0x00000010 | 0x00001000 | 0x00020000


def _decode_win32_status(status_code: int, attributes: int) -> tuple[str, bool]:
    # PRINTER_ATTRIBUTE_WORK_OFFLINE = 0x00000400
    work_offline = bool(attributes & 0x00000400)
    if work_offline:
        return "Offline", False
    labels = [name for bit, name in _STATUS_FLAGS.items() if status_code & bit]
    if not labels:
        return "Ready", True
    is_online = not bool(status_code & _OFFLINE_MASK)
    return ", ".join(labels), is_online


class PrinterManager:
    """Discovers Windows printers, checks status, and routes jobs to TSPL or Driver backend."""

    def __init__(
        self,
        tsc_printer: Optional[TSCPrinter] = None,
        windows_printer: Optional[WindowsDriverPrinter] = None,
    ) -> None:
        self._tsc = tsc_printer or TSCPrinter()
        self._windows = windows_printer or WindowsDriverPrinter()

    def discover_printers(self) -> list[PrinterInfo]:
        """List all installed Windows printers with online/TSC detection."""
        printers: list[PrinterInfo] = []
        default_name = ""
        try:
            default_info = QPrinterInfo.defaultPrinter()
            if not default_info.isNull():
                default_name = default_info.printerName()
        except Exception:
            pass

        try:
            import win32print  # type: ignore[import-untyped]

            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            raw_list = win32print.EnumPrinters(flags, None, 2)
            for info in raw_list:
                name = str(info.get("pPrinterName") or "")
                port = str(info.get("pPortName") or "")
                driver = str(info.get("pDriverName") or "")
                status_code = int(info.get("Status") or 0)
                attributes = int(info.get("Attributes") or 0)
                status_text, is_online = _decode_win32_status(status_code, attributes)
                likely_tsc = "tsc" in name.lower() or "tsc" in driver.lower()
                printers.append(
                    PrinterInfo(
                        name=name,
                        port=port,
                        driver_name=driver,
                        status_text=status_text,
                        is_online=is_online,
                        is_default=(name == default_name),
                        likely_tsc=likely_tsc,
                    )
                )
            return printers
        except Exception as exc:
            logger.debug("win32print enumeration failed (%s); falling back to Qt.", exc)

        for qp in QPrinterInfo.availablePrinters():
            name = qp.printerName()
            printers.append(
                PrinterInfo(
                    name=name,
                    driver_name=qp.description(),
                    status_text="Ready",
                    is_online=True,
                    is_default=qp.isDefault(),
                    likely_tsc="tsc" in name.lower() or "tsc" in qp.description().lower(),
                )
            )
        return printers

    def get_printer_status(self, printer_name: str) -> Optional[PrinterInfo]:
        if not printer_name.strip():
            return None
        for info in self.discover_printers():
            if info.name == printer_name:
                return info
        return None

    def resolve_backend(self, config: PrinterConfig) -> BasePrinter:
        if config.backend == PrinterBackend.TSPL:
            return self._tsc
        if config.backend == PrinterBackend.WINDOWS_DRIVER:
            return self._windows

        # AUTO mode: prefer TSPL for TSC printers, fallback to Windows driver otherwise
        info = self.get_printer_status(config.printer_name)
        if info and info.likely_tsc:
            return self._tsc
        if "tsc" in config.printer_name.lower():
            return self._tsc
        return self._windows

    def validate_before_print(self, quantity: int, config: PrinterConfig) -> None:
        if not isinstance(quantity, int) or quantity < 1:
            raise InvalidQuantityError("Print quantity must be a positive integer (1 or greater).")

        if config.simulate_if_no_printer and not config.printer_name.strip():
            return

        if not config.printer_name.strip():
            raise PrinterNotFoundError("No printer selected. Open Printer Settings and choose a printer.")

        info = self.get_printer_status(config.printer_name)
        if info is None:
            raise PrinterNotFoundError(
                f"Configured printer '{config.printer_name}' is not installed or disconnected."
            )
        if not info.is_online:
            raise PrinterOfflineError(
                f"Printer '{config.printer_name}' is currently {info.status_text}. "
                "Check power, USB/network cable, and label media."
            )

    def print_sticker(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> PrintExecutionResult:
        self.validate_before_print(quantity=quantity, config=config)
        backend = self.resolve_backend(config)
        try:
            return backend.print_sticker(plan=plan, quantity=quantity, config=config)
        except PrinterError:
            if config.backend == PrinterBackend.AUTO and backend is self._tsc:
                logger.warning(
                    "TSPL backend failed for '%s'; attempting Windows driver fallback.",
                    config.printer_name,
                )
                return self._windows.print_sticker(plan=plan, quantity=quantity, config=config)
            raise

    def test_print(self, config: PrinterConfig) -> PrintExecutionResult:
        self.validate_before_print(quantity=1, config=config)
        backend = self.resolve_backend(config)
        return backend.test_print(config=config)

    def calibrate(self, config: PrinterConfig) -> PrintExecutionResult:
        self.validate_before_print(quantity=1, config=config)
        return self._tsc.calibrate(config=config)

    def get_tspl_diagnostic_text(
        self,
        plan: StickerLayoutPlan,
        quantity: int,
        config: PrinterConfig,
    ) -> str:
        return self._tsc.build_tspl_vector_preview(plan=plan, quantity=quantity, config=config)
