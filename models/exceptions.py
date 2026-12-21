"""Domain exceptions with user-friendly messages for SmartLabel."""

from __future__ import annotations


class SmartLabelError(Exception):
    """Base exception for SmartLabel domain errors."""

    def __init__(self, user_message: str, details: str | None = None) -> None:
        self.user_message = user_message
        self.details = details or user_message
        super().__init__(self.details)


class DataSourceError(SmartLabelError):
    """Raised when a data source operation fails."""


class WorkbookLoadError(DataSourceError):
    """Raised when an Excel workbook or worksheet cannot be opened or parsed."""


class WorkbookLockedError(DataSourceError):
    """Raised when the Excel workbook is locked by another process (e.g. Excel open)."""


class ExcelReloadError(DataSourceError):
    """Raised when an explicit Excel reload fails validation or file access."""


class DuplicateItemError(DataSourceError):
    """Raised when duplicate Item Numbers exist and strict mode is requested."""


class ProductNotFoundError(DataSourceError):
    """Raised when no matching Item No. or Product Name is found."""


class InvalidProductDataError(DataSourceError):
    """Raised when a matched row is missing required fields such as Product Name."""


class BarcodeValidationError(SmartLabelError):
    """Raised when barcode data is missing, malformed, or fails symbology rules."""


class LayoutOverflowError(SmartLabelError):
    """Raised when sticker content cannot fit within minimum readable bounds."""


class PrinterError(SmartLabelError):
    """Raised when printer communication or print job submission fails."""


class PrinterNotFoundError(PrinterError):
    """Raised when the configured printer cannot be found on Windows."""


class PrinterOfflineError(PrinterError):
    """Raised when the target printer is offline or in an error state."""


class InvalidQuantityError(SmartLabelError):
    """Raised when print quantity is not a positive integer."""


class AuthorizationError(SmartLabelError):
    """Raised when an operator attempts an administrator-only action."""
