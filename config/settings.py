"""Settings persistence and Windows DPAPI secret-protection helpers."""

from __future__ import annotations

import base64
import json
import logging
import os
from typing import TYPE_CHECKING

from models.settings import AppSettings

if TYPE_CHECKING:
    from database.sqlite_db import SQLiteDatabase

logger = logging.getLogger("smartlabel.settings")

_DPAPI_PREFIX = "dpapi:"


def protect_secret(plaintext: str) -> str:
    """Encrypt secret with Windows DPAPI when available; otherwise return as-is."""
    if not plaintext or os.name != "nt":
        return plaintext
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [
                ("cbData", wintypes.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_byte)),
            ]

        raw = plaintext.encode("utf-8")
        buf = ctypes.create_string_buffer(raw, len(raw))
        in_blob = DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte)))
        out_blob = DATA_BLOB()

        if ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(in_blob), "SmartLabel", None, None, None, 0, ctypes.byref(out_blob)
        ):
            try:
                encrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
                return _DPAPI_PREFIX + base64.b64encode(encrypted).decode("ascii")
            finally:
                ctypes.windll.kernel32.LocalFree(out_blob.pbData)
    except Exception:
        logger.debug("DPAPI protection unavailable; storing setting normally.")
    return plaintext


def unprotect_secret(stored: str) -> str:
    """Decrypt DPAPI-protected secret if prefixed."""
    if not stored or not stored.startswith(_DPAPI_PREFIX) or os.name != "nt":
        return stored
    try:
        import ctypes
        from ctypes import wintypes

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [
                ("cbData", wintypes.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_byte)),
            ]

        raw = base64.b64decode(stored[len(_DPAPI_PREFIX) :])
        buf = ctypes.create_string_buffer(raw, len(raw))
        in_blob = DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_byte)))
        out_blob = DATA_BLOB()

        if ctypes.windll.crypt32.CryptUnprotectData(
            ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
        ):
            try:
                decrypted = ctypes.string_at(out_blob.pbData, out_blob.cbData)
                return decrypted.decode("utf-8")
            finally:
                ctypes.windll.kernel32.LocalFree(out_blob.pbData)
    except Exception:
        logger.warning("Failed to decrypt stored credential; returning empty string.")
        return ""
    return ""


class SettingsManager:
    """Loads and persists AppSettings in SQLite."""

    SETTINGS_KEY = "app_settings"

    def __init__(self, db: SQLiteDatabase) -> None:
        self._db = db

    def load(self) -> AppSettings:
        """Load persisted AppSettings or return defaults (migrating legacy keys safely)."""
        raw = self._db.get_setting(self.SETTINGS_KEY)
        if not raw:
            settings = AppSettings()
            self.save(settings)
            return settings
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                # Legacy migration: map worksheet_name -> product_sheet_name if absent
                excel = data.get("excel")
                if isinstance(excel, dict) and "worksheet_name" in excel and not excel.get("product_sheet_name"):
                    excel["product_sheet_name"] = excel.get("worksheet_name") or "Product Master"
            return AppSettings.model_validate(data)
        except Exception as exc:
            logger.error("Corrupted settings in DB (%s); falling back to defaults.", exc)
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        """Persist AppSettings to SQLite."""
        payload = settings.model_dump_json()
        self._db.set_setting(self.SETTINGS_KEY, payload)

    def update_last_excel(self, workbook_path: str, product_sheet: str, barcode_sheet: str) -> AppSettings:
        """Convenience helper to remember last selected Excel workbook and sheets."""
        settings = self.load()
        settings.excel.workbook_path = workbook_path
        settings.excel.product_sheet_name = product_sheet
        settings.excel.barcode_sheet_name = barcode_sheet
        self.save(settings)
        return settings
