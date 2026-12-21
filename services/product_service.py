"""Product lookup orchestration over the Excel workbook data source."""

from __future__ import annotations

from typing import Optional

from data_sources.base import BaseDataSource, ConnectionTestResult
from models.product import ExcelValidationReport, LookupResult, ProductRecord


class ProductService:
    """Coordinates search, reload, validation, and product browsing."""

    def __init__(self, data_source: BaseDataSource) -> None:
        self._data_source = data_source

    @property
    def data_source(self) -> BaseDataSource:
        return self._data_source

    def set_data_source(self, data_source: BaseDataSource) -> None:
        self._data_source = data_source

    def test_connection(self) -> ConnectionTestResult:
        return self._data_source.test_connection()

    def reload_and_validate(self) -> ExcelValidationReport:
        return self._data_source.reload_and_validate()

    def get_last_validation_report(self) -> Optional[ExcelValidationReport]:
        return self._data_source.get_last_validation_report()

    def list_products(self, limit: int = 1000) -> list[ProductRecord]:
        return self._data_source.list_products(limit=limit)

    def search(self, query: str) -> LookupResult:
        return self._data_source.search(query)
