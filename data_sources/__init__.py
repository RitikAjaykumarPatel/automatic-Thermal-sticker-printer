"""Data sources package and factory helper."""

from data_sources.base import BaseDataSource, ConnectionTestResult
from data_sources.excel_source import ExcelDataSource
from models.layout import BarcodeFormat
from models.settings import AppSettings


def create_data_source(settings: AppSettings) -> ExcelDataSource:
    """Instantiate the Excel workbook data source from application settings."""
    return ExcelDataSource(
        config=settings.excel,
        barcode_format=settings.layout.barcode.format,
    )


__all__ = [
    "BaseDataSource",
    "ConnectionTestResult",
    "ExcelDataSource",
    "create_data_source",
]
