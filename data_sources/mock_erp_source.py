"""Mock ERP data source for testing ERP Mode switching without a live server."""

from __future__ import annotations

from data_sources.base import BaseDataSource, ConnectionTestResult
from models.product import LookupResult, ProductRecord, StickerLine

_MOCK_ERP_RECORDS: dict[str, dict[str, object]] = {
    "01291": {
        "product_name": "Cotton Shirt",
        "sticker_code": "01",
        "lines": ["PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None],
    },
    "01399": {
        "product_name": "Formal Shirt",
        "sticker_code": "02",
        "lines": ["FORMAL SHIRT", "SIZE L", "BLACK", "MRP 1899", "NEW", None],
    },
    "01450": {
        "product_name": "Denim Jeans",
        "sticker_code": "03",
        "lines": ["DENIM JEANS", "SIZE 32", "BLUE", "MRP 2199", "COLLECTION", "WASHED"],
    },
    "00905": {
        "product_name": "Linen Kurta",
        "sticker_code": "05",
        "lines": ["PURE LINEN KURTA", "SIZE M", None, "IVORY", "FESTIVE EDITION", None],
    },
}


class MockERPDataSource(BaseDataSource):
    """In-memory mock adapter simulating future eCCOUNT ERP responses."""

    def __init__(self, simulate_disconnected: bool = False) -> None:
        self._simulate_disconnected = simulate_disconnected

    @property
    def source_name(self) -> str:
        return "Mock ERP (eCCOUNT Simulator)"

    def test_connection(self) -> ConnectionTestResult:
        if self._simulate_disconnected:
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message="Simulated ERP disconnection active.",
            )
        return ConnectionTestResult(
            ok=True,
            source_name=self.source_name,
            message=f"Mock ERP simulator ready ({len(_MOCK_ERP_RECORDS)} sample plans).",
            details=[f"Sample Plans: {', '.join(sorted(_MOCK_ERP_RECORDS.keys()))}"],
        )

    def list_available_plans(self, limit: int = 100) -> list[str]:
        return sorted(_MOCK_ERP_RECORDS.keys())[:limit]

    def list_products(self, limit: int = 500) -> list[ProductRecord]:
        if self._simulate_disconnected:
            return []
        products: list[ProductRecord] = []
        for plan_no in self.list_available_plans(limit=limit):
            res = self.lookup_plan(plan_no)
            if res.found and res.product is not None:
                products.append(res.product)
        return products

    def lookup_plan(self, plan_no: str) -> LookupResult:
        target = (plan_no or "").strip()
        if not target:
            return LookupResult(
                found=False,
                plan_no="",
                source_name=self.source_name,
                error_message="Please enter a Plan No.",
            )
        if self._simulate_disconnected:
            return LookupResult(
                found=False,
                plan_no=target,
                source_name=self.source_name,
                error_message="Mock ERP is currently offline.",
            )

        entry = _MOCK_ERP_RECORDS.get(target)
        if not entry:
            return LookupResult(
                found=False,
                plan_no=target,
                source_name=self.source_name,
                error_message=f"PRODUCT NOT FOUND for Plan No. '{target}'.",
            )

        raw_lines = list(entry["lines"])  # type: ignore[arg-type]
        populated = [
            StickerLine(line_number=i + 1, text=txt)
            for i, txt in enumerate(raw_lines)
            if txt
        ]
        product = ProductRecord(
            plan_no=target,
            product_name=str(entry["product_name"]),
            sticker_code=str(entry["sticker_code"]),
            raw_lines=raw_lines,
            populated_lines=populated,
            source_name=self.source_name,
        )
        return LookupResult(
            found=True,
            plan_no=target,
            product=product,
            duplicate_count=1,
            source_name=self.source_name,
        )
