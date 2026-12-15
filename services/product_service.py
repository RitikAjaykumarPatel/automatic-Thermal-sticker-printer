"""Product lookup orchestration independent of underlying Excel/ERP data source."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from data_sources.base import BaseDataSource, ConnectionTestResult
from models.colour import ColourResolution
from models.product import LookupResult, ProductRecord
from services.colour_service import ColourService


@dataclass
class ProductLookupBundle:
    """Combined lookup outcome including resolved Colour Master info."""

    lookup: LookupResult
    colour: Optional[ColourResolution] = None


class ProductService:
    """Coordinates product lookup and colour resolution across interchangeable data sources."""

    def __init__(self, data_source: BaseDataSource, colour_service: ColourService) -> None:
        self._data_source = data_source
        self._colour_service = colour_service

    @property
    def data_source(self) -> BaseDataSource:
        return self._data_source

    def set_data_source(self, data_source: BaseDataSource) -> None:
        self._data_source = data_source

    def test_connection(self) -> ConnectionTestResult:
        return self._data_source.test_connection()

    def list_available_plans(self, limit: int = 100) -> list[str]:
        return self._data_source.list_available_plans(limit=limit)

    def list_products(self, limit: int = 500) -> list[ProductRecord]:
        return self._data_source.list_products(limit=limit)

    def lookup_product(self, plan_no: str) -> ProductLookupBundle:
        lookup = self._data_source.lookup_plan(plan_no)
        colour: Optional[ColourResolution] = None
        if lookup.found and lookup.product is not None:
            colour = self._colour_service.resolve_colour(lookup.product.sticker_code)
            if colour.warning_message and colour.warning_message not in lookup.warnings:
                lookup.warnings.append(colour.warning_message)
        return ProductLookupBundle(lookup=lookup, colour=colour)
