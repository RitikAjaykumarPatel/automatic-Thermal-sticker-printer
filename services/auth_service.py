"""Administrator authentication service using Argon2id password hashing."""

from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from database.sqlite_db import SQLiteDatabase
from models.auth import UserRole
from models.exceptions import AuthorizationError

logger = logging.getLogger("smartlabel.auth")

MIN_PASSWORD_LENGTH = 8


class AuthService:
    """Manages first-time admin setup, Argon2id verification, role checks, and auto-lock."""

    def __init__(self, db: SQLiteDatabase, auto_lock_minutes: int = 10) -> None:
        self._db = db
        self._hasher = PasswordHasher(
            time_cost=3,
            memory_cost=65536,
            parallelism=2,
            hash_len=32,
            salt_len=16,
        )
        self._role: UserRole = UserRole.OPERATOR
        self._auto_lock_minutes = max(1, auto_lock_minutes)
        self._last_activity_mono: Optional[float] = None

    @property
    def current_role(self) -> UserRole:
        self.check_auto_lock()
        return self._role

    @property
    def is_admin(self) -> bool:
        return self.current_role == UserRole.ADMIN

    @property
    def auto_lock_minutes(self) -> int:
        return self._auto_lock_minutes

    def set_auto_lock_minutes(self, minutes: int) -> None:
        self._auto_lock_minutes = max(1, min(120, int(minutes)))

    def is_admin_configured(self) -> bool:
        """Return True if an administrator password hash is stored in SQLite."""
        with self._db.connection() as conn:
            row = conn.execute("SELECT 1 FROM admin_auth WHERE id = 1").fetchone()
            return row is not None

    def setup_admin_password(self, new_password: str) -> None:
        """Create the initial administrator password (fails if already configured)."""
        if self.is_admin_configured():
            raise AuthorizationError(
                "Administrator password is already configured. Use Change Password instead."
            )
        self._validate_password_policy(new_password)
        pw_hash = self._hasher.hash(new_password)
        now = datetime.now().isoformat(timespec="seconds")
        with self._db.connection() as conn:
            conn.execute(
                """
                INSERT INTO admin_auth (id, password_hash, created_at, updated_at)
                VALUES (1, ?, ?, ?)
                """,
                (pw_hash, now, now),
            )
        self._role = UserRole.ADMIN
        self._last_activity_mono = time.monotonic()
        logger.info("Administrator account initialized with Argon2id password hash.")

    def verify_password(self, password: str) -> bool:
        """Verify candidate password against stored Argon2id hash."""
        if not password:
            return False
        with self._db.connection() as conn:
            row = conn.execute(
                "SELECT password_hash FROM admin_auth WHERE id = 1"
            ).fetchone()
        if row is None:
            return False
        stored_hash = str(row["password_hash"])
        try:
            ok = self._hasher.verify(stored_hash, password)
            if ok and self._hasher.check_needs_rehash(stored_hash):
                self._store_rehash(password)
            return ok
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False

    def _store_rehash(self, password: str) -> None:
        pw_hash = self._hasher.hash(password)
        now = datetime.now().isoformat(timespec="seconds")
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE admin_auth SET password_hash = ?, updated_at = ? WHERE id = 1",
                (pw_hash, now),
            )

    def unlock_admin(self, password: str) -> bool:
        """Attempt to elevate session to Administrator role."""
        if not self.is_admin_configured():
            return False
        if not self.verify_password(password):
            logger.warning("Failed administrator login attempt.")
            return False
        self._role = UserRole.ADMIN
        self._last_activity_mono = time.monotonic()
        logger.info("Administrator session unlocked.")
        return True

    def lock_admin(self) -> None:
        """Drop session back to Operator role."""
        if self._role == UserRole.ADMIN:
            logger.info("Administrator session locked.")
        self._role = UserRole.OPERATOR
        self._last_activity_mono = None

    def change_admin_password(self, current_password: str, new_password: str) -> None:
        """Change administrator password after verifying the current password."""
        self.require_admin("Change Administrator Password")
        if not self.verify_password(current_password):
            raise AuthorizationError("Current administrator password is incorrect.")
        self._validate_password_policy(new_password)
        if current_password == new_password:
            raise AuthorizationError("New password must be different from the current password.")
        pw_hash = self._hasher.hash(new_password)
        now = datetime.now().isoformat(timespec="seconds")
        with self._db.connection() as conn:
            conn.execute(
                "UPDATE admin_auth SET password_hash = ?, updated_at = ? WHERE id = 1",
                (pw_hash, now),
            )
        self.touch_activity()
        logger.info("Administrator password changed successfully.")

    def touch_activity(self) -> None:
        if self._role == UserRole.ADMIN:
            self._last_activity_mono = time.monotonic()

    def remaining_lock_seconds(self) -> int:
        if self._role != UserRole.ADMIN or self._last_activity_mono is None:
            return 0
        elapsed = time.monotonic() - self._last_activity_mono
        remaining = self._auto_lock_minutes * 60 - elapsed
        return max(0, int(remaining))

    def check_auto_lock(self) -> bool:
        """Auto-lock admin session if inactivity timeout elapsed. Returns True if locked now."""
        if self._role == UserRole.ADMIN and self._last_activity_mono is not None:
            elapsed = time.monotonic() - self._last_activity_mono
            if elapsed >= self._auto_lock_minutes * 60:
                self.lock_admin()
                logger.info("Administrator session auto-locked due to inactivity.")
                return True
        return False

    def require_admin(self, action_name: str = "Protected action") -> None:
        """Enforce Administrator role in application logic."""
        if self.check_auto_lock() or self._role != UserRole.ADMIN:
            raise AuthorizationError(
                f"Administrator authentication required for: {action_name}."
            )
        self.touch_activity()

    @staticmethod
    def _validate_password_policy(password: str) -> None:
        if not password or len(password) < MIN_PASSWORD_LENGTH:
            raise AuthorizationError(
                f"Password must be at least {MIN_PASSWORD_LENGTH} characters long."
            )
