"""Data sources package and factory helper."""

from data_sources.base import BaseDataSource, ConnectionTestResult
from data_sources.erp_source import ERPDataSource
from data_sources.excel_source import ExcelDataSource
from data_sources.mock_erp_source import MockERPDataSource
from models.settings import AppSettings, DataSourceMode


def create_data_source(settings: AppSettings) -> BaseDataSource:
    """Instantiate the active data source based on application settings."""
    if settings.active_data_source == DataSourceMode.EXCEL:
        return ExcelDataSource(settings.excel)
    if settings.active_data_source == DataSourceMode.MOCK_ERP:
        return MockERPDataSource()
    if settings.active_data_source == DataSourceMode.ERP:
        return ERPDataSource(settings.erp)
    return ExcelDataSource(settings.excel)


__all__ = [
    "BaseDataSource",
    "ConnectionTestResult",
    "ERPDataSource",
    "ExcelDataSource",
    "MockERPDataSource",
    "create_data_source",
]
