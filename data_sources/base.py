"""Abstract base interface for interchangeable SmartLabel data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from pydantic import BaseModel, Field

from models.product import LookupResult, ProductRecord


class ConnectionTestResult(BaseModel):
    """Result of testing connectivity/readiness of a data source."""

    ok: bool
    source_name: str
    message: str
    details: list[str] = Field(default_factory=list)


class BaseDataSource(ABC):
    """Contract that all SmartLabel data sources (Excel, ERP, MockERP) must implement."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Human-readable name of the data source (e.g. 'Excel', 'eCCOUNT ERP')."""

    @abstractmethod
    def test_connection(self) -> ConnectionTestResult:
        """Verify that the data source is configured, reachable, and readable."""

    @abstractmethod
    def lookup_plan(self, plan_no: str) -> LookupResult:
        """Look up a single product strictly by exact Plan No. (preserving leading zeros)."""

    def list_available_plans(self, limit: int = 100) -> list[str]:
        """Optional helper to list available Plan Numbers for quick diagnostics."""
        return []

    def list_products(self, limit: int = 500) -> list[ProductRecord]:
        """Optional helper returning product records for in-app browsing."""
        return []

    def scan_duplicate_plans(self) -> dict[str, list[int]]:
        """Optional helper returning duplicate Plan Numbers and their row locations."""
        return {}
