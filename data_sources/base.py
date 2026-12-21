"""Abstract base interface for SmartLabel data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from pydantic import BaseModel, Field

from models.product import ExcelValidationReport, LookupResult, ProductRecord


class ConnectionTestResult(BaseModel):
    """Result of testing connectivity/readiness of a data source."""

    ok: bool
    source_name: str
    message: str
    details: list[str] = Field(default_factory=list)


class BaseDataSource(ABC):
    """Contract for SmartLabel product data sources."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable name of the data source (e.g. 'Excel')."""

    @abstractmethod
    def test_connection(self) -> ConnectionTestResult:
        """Verify that the data source is configured, reachable, and readable."""

    @abstractmethod
    def search(self, query: str) -> LookupResult:
        """Search by exact Item No. or partial Product Name."""

    def reload_and_validate(self) -> ExcelValidationReport:
        """Explicitly reload and validate the data source snapshot."""
        raise NotImplementedError

    def list_products(self, limit: int = 500) -> list[ProductRecord]:
        """Return loaded product records for in-app browsing."""
        return []

    def get_last_validation_report(self) -> Optional[ExcelValidationReport]:
        """Return the latest validation report, if available."""
        return None
