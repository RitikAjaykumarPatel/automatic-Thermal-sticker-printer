"""Tests for Argon2id authentication, RBAC enforcement, auto-lock, and audit log."""

from __future__ import annotations

import pytest

from database.sqlite_db import SQLiteDatabase
from models.exceptions import AuthorizationError
from services.audit_service import AuditService
from services.auth_service import AuthService


def test_first_time_setup_argon2_hash_and_login(temp_db: SQLiteDatabase) -> None:
    auth = AuthService(temp_db, auto_lock_minutes=5)
    assert not auth.is_admin_configured()
    assert not auth.is_admin

    with pytest.raises(AuthorizationError):
        auth.setup_admin_password("short")

    auth.setup_admin_password("StrongAdmin#2026")
    assert auth.is_admin_configured()
    assert auth.is_admin

    # Hash in SQLite must be Argon2id, never plaintext
    with temp_db.connection() as conn:
        stored = conn.execute("SELECT password_hash FROM admin_auth WHERE id = 1").fetchone()["password_hash"]
    assert stored.startswith("$argon2id$")
    assert "StrongAdmin#2026" not in stored

    auth.lock_admin()
    assert not auth.is_admin
    with pytest.raises(AuthorizationError):
        auth.require_admin("Modify Barcode Settings")

    assert not auth.unlock_admin("WrongPass123")
    assert auth.unlock_admin("StrongAdmin#2026")
    assert auth.is_admin


def test_password_change_and_auto_lock(temp_db: SQLiteDatabase) -> None:
    auth = AuthService(temp_db, auto_lock_minutes=1)
    auth.setup_admin_password("OldPass#1234")

    with pytest.raises(AuthorizationError):
        auth.change_admin_password("WrongOld", "NewPass#5678")

    auth.change_admin_password("OldPass#1234", "NewPass#5678")
    auth.lock_admin()
    assert not auth.unlock_admin("OldPass#1234")
    assert auth.unlock_admin("NewPass#5678")

    # Simulate elapsed inactivity timeout
    auth._last_activity_mono -= 120.0  # type: ignore[operator]
    assert auth.check_auto_lock() is True
    assert not auth.is_admin


def test_audit_log_redacts_secrets(temp_db: SQLiteDatabase) -> None:
    audit = AuditService(temp_db)
    audit.record(
        action="Admin Setting Changed",
        setting_name="barcode",
        previous_value="enabled=False",
        new_value="enabled=True",
        details="password=my_secret_pw",
    )
    rows = audit.query_logs()
    assert len(rows) == 1
    assert "my_secret_pw" not in rows[0].details
    assert "[REDACTED]" in rows[0].details
