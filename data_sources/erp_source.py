"""Read-only HTTP adapter for the company's custom local eCCOUNT ERP."""

from __future__ import annotations

import logging
from typing import Any, Optional
from urllib.parse import quote

import httpx

from data_sources.base import BaseDataSource, ConnectionTestResult
from models.exceptions import ERPAuthenticationError, ERPConnectionError
from models.product import LookupResult, ProductRecord, StickerLine
from models.settings import ERPAuthType, ERPConfig

logger = logging.getLogger("smartlabel.erp")


def _extract_field(payload: dict[str, Any], field_path: str) -> Optional[str]:
    """Extract a value using a flat key or dot-separated JSON path."""
    if not field_path:
        return None
    current: Any = payload
    for part in field_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    if current is None:
        return None
    text = str(current).strip()
    return text if text else None


class ERPDataSource(BaseDataSource):
    """Configurable read-only ERP adapter for eCCOUNT (no hardcoded API assumptions)."""

    def __init__(self, config: ERPConfig) -> None:
        self._config = config

    @property
    def source_name(self) -> str:
        return "eCCOUNT ERP"

    def _validate_configured(self, require_lookup: bool = True) -> Optional[str]:
        if not self._config.server_url.strip():
            return "eCCOUNT ERP Server URL is not configured."
        if require_lookup and not self._config.lookup_endpoint.strip():
            return "eCCOUNT ERP Plan Lookup endpoint is not configured."
        return None

    def _build_client_kwargs(self) -> dict[str, Any]:
        headers: dict[str, str] = {"Accept": "application/json"}
        auth: Optional[tuple[str, str]] = None

        if self._config.auth_type == ERPAuthType.API_KEY:
            header_name = self._config.api_key_header.strip() or "X-API-Key"
            headers[header_name] = self._config.api_key_or_token
        elif self._config.auth_type == ERPAuthType.BEARER_TOKEN:
            headers["Authorization"] = f"Bearer {self._config.api_key_or_token}"
        elif self._config.auth_type == ERPAuthType.BASIC:
            auth = (self._config.username, self._config.password)

        return {
            "base_url": self._config.server_url.strip().rstrip("/"),
            "headers": headers,
            "auth": auth,
            "timeout": float(self._config.timeout_seconds),
            "verify": bool(self._config.verify_ssl),
        }

    def test_connection(self) -> ConnectionTestResult:
        err = self._validate_configured(require_lookup=False)
        if err:
            return ConnectionTestResult(ok=False, source_name=self.source_name, message=err)

        health_path = self._config.health_endpoint.strip()
        if not health_path:
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message="Health/Status endpoint is not configured yet. Configure it once eCCOUNT API details are finalized.",
            )

        path = health_path if health_path.startswith("/") else f"/{health_path}"
        try:
            with httpx.Client(**self._build_client_kwargs()) as client:
                response = client.get(path)
        except httpx.TimeoutException as exc:
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message=f"Connection to eCCOUNT ERP timed out after {self._config.timeout_seconds:.1f}s.",
                details=[str(exc)],
            )
        except httpx.RequestError as exc:
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message="Unable to reach the local eCCOUNT ERP server.",
                details=[str(exc)],
            )

        if response.status_code in (401, 403):
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message=f"Authentication failed with eCCOUNT ERP (HTTP {response.status_code}). Check credentials.",
            )
        if response.status_code >= 400:
            return ConnectionTestResult(
                ok=False,
                source_name=self.source_name,
                message=f"eCCOUNT ERP returned HTTP {response.status_code}.",
            )
        return ConnectionTestResult(
            ok=True,
            source_name=self.source_name,
            message=f"Connected to eCCOUNT ERP (HTTP {response.status_code}).",
            details=[f"Server: {self._config.server_url}", f"Endpoint: {path}"],
        )

    def lookup_plan(self, plan_no: str) -> LookupResult:
        target = (plan_no or "").strip()
        if not target:
            return LookupResult(
                found=False,
                plan_no="",
                source_name=self.source_name,
                error_message="Please enter a Plan No.",
            )

        err = self._validate_configured(require_lookup=True)
        if err:
            raise ERPConnectionError(err)

        endpoint_tpl = self._config.lookup_endpoint.strip()
        if "{plan_no}" in endpoint_tpl:
            path = endpoint_tpl.replace("{plan_no}", quote(target, safe=""))
            params = None
        else:
            path = endpoint_tpl
            params = {self._config.field_mapping.plan_no_field or "plan_no": target}

        if not path.startswith("/"):
            path = f"/{path}"

        try:
            with httpx.Client(**self._build_client_kwargs()) as client:
                response = client.get(path, params=params)
        except httpx.TimeoutException as exc:
            raise ERPConnectionError(
                f"eCCOUNT ERP lookup timed out after {self._config.timeout_seconds:.1f}s.",
                details=str(exc),
            ) from exc
        except httpx.RequestError as exc:
            raise ERPConnectionError(
                "Could not connect to the local eCCOUNT ERP server. Verify server status and network.",
                details=str(exc),
            ) from exc

        if response.status_code in (401, 403):
            raise ERPAuthenticationError(
                f"eCCOUNT ERP rejected the configured credentials (HTTP {response.status_code})."
            )
        if response.status_code == 404:
            return LookupResult(
                found=False,
                plan_no=target,
                source_name=self.source_name,
                error_message=f"PRODUCT NOT FOUND for Plan No. '{target}'.",
            )
        if response.status_code >= 400:
            raise ERPConnectionError(
                f"eCCOUNT ERP returned an error (HTTP {response.status_code})."
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise ERPConnectionError(
                "eCCOUNT ERP returned an invalid non-JSON response.", details=str(exc)
            ) from exc

        if isinstance(data, list):
            if not data:
                return LookupResult(
                    found=False,
                    plan_no=target,
                    source_name=self.source_name,
                    error_message=f"PRODUCT NOT FOUND for Plan No. '{target}'.",
                )
            payload = data[0]
            duplicate_count = len(data)
        elif isinstance(data, dict):
            payload = data
            duplicate_count = 1
        else:
            raise ERPConnectionError("Unexpected JSON payload structure from eCCOUNT ERP.")

        fm = self._config.field_mapping
        returned_plan = _extract_field(payload, fm.plan_no_field) or target
        if returned_plan != target:
            return LookupResult(
                found=False,
                plan_no=target,
                source_name=self.source_name,
                error_message=f"PRODUCT NOT FOUND for Plan No. '{target}'.",
            )

        product_name = _extract_field(payload, fm.product_name_field) or ""
        sticker_code = _extract_field(payload, fm.sticker_code_field) or ""
        raw_lines = [
            _extract_field(payload, fm.line_1_field),
            _extract_field(payload, fm.line_2_field),
            _extract_field(payload, fm.line_3_field),
            _extract_field(payload, fm.line_4_field),
            _extract_field(payload, fm.line_5_field),
            _extract_field(payload, fm.line_6_field),
        ]
        populated = [
            StickerLine(line_number=i + 1, text=txt)
            for i, txt in enumerate(raw_lines)
            if txt
        ]

        warnings: list[str] = []
        if duplicate_count > 1:
            warnings.append(f"ERP returned {duplicate_count} records for Plan No. '{target}'; using first.")
        if not product_name:
            warnings.append(f"Product Name is missing in ERP response for Plan No. '{target}'.")
        if not sticker_code:
            warnings.append(f"Sticker Code is missing in ERP response for Plan No. '{target}'.")
        if not populated:
            warnings.append("All sticker lines (Line 1–Line 6) are empty in ERP response.")

        record = ProductRecord(
            plan_no=target,
            product_name=product_name,
            sticker_code=sticker_code,
            raw_lines=raw_lines,
            populated_lines=populated,
            source_name=self.source_name,
            warnings=warnings,
        )
        return LookupResult(
            found=True,
            plan_no=target,
            product=record,
            duplicate_count=duplicate_count,
            warnings=warnings,
            source_name=self.source_name,
        )
