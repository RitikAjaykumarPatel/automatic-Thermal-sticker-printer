"""Tests for MockERPDataSource, ERPDataSource, and source interchangeability."""

from __future__ import annotations

import json
import httpx
import pytest

from data_sources.erp_source import ERPDataSource
from data_sources.mock_erp_source import MockERPDataSource
from database.sqlite_db import SQLiteDatabase
from models.exceptions import ERPAuthenticationError, ERPConnectionError
from models.settings import ERPAuthType, ERPConfig
from services.colour_service import ColourService
from services.product_service import ProductService


def test_mock_erp_lookup_and_interchangeability(temp_db: SQLiteDatabase) -> None:
    colour_svc = ColourService(temp_db)
    mock_erp = MockERPDataSource()
    svc = ProductService(mock_erp, colour_svc)

    bundle = svc.lookup_product("01291")
    assert bundle.lookup.found
    assert bundle.lookup.product is not None
    assert bundle.lookup.product.product_name == "Cotton Shirt"
    assert bundle.colour is not None
    assert bundle.colour.hex_code == "#D92D35"


def test_erp_unconfigured_honest_failure() -> None:
    erp = ERPDataSource(ERPConfig())
    conn = erp.test_connection()
    assert not conn.ok
    assert "not configured" in conn.message.lower()
    with pytest.raises(ERPConnectionError):
        erp.lookup_plan("01291")


def test_erp_http_mapping_and_auth_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("Authorization") != "Bearer valid-token":
            return httpx.Response(401, json={"error": "Unauthorized"})
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/plans/01291":
            return httpx.Response(
                200,
                json={
                    "plan_no": "01291",
                    "product_name": "Cotton Shirt",
                    "sticker_code": "01",
                    "line_1": "PREMIUM COTTON",
                    "line_2": "SIZE XL",
                    "line_3": "NAVY BLUE",
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    orig_client = httpx.Client

    def patched_client(**kwargs: object) -> httpx.Client:
        kwargs["transport"] = transport
        return orig_client(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(httpx, "Client", patched_client)

    cfg = ERPConfig(
        server_url="http://192.168.1.50:8080",
        health_endpoint="/health",
        lookup_endpoint="/plans/{plan_no}",
        auth_type=ERPAuthType.BEARER_TOKEN,
        api_key_or_token="valid-token",
    )
    erp = ERPDataSource(cfg)
    assert erp.test_connection().ok

    found = erp.lookup_plan("01291")
    assert found.found
    assert found.product is not None
    assert found.product.product_name == "Cotton Shirt"
    assert found.product.populated_count == 3

    miss = erp.lookup_plan("99999")
    assert not miss.found

    bad_cfg = cfg.model_copy(update={"api_key_or_token": "wrong-token"})
    with pytest.raises(ERPAuthenticationError):
        ERPDataSource(bad_cfg).lookup_plan("01291")
