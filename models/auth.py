"""Role-based access control and audit log domain models."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class UserRole(str, Enum):
    OPERATOR = "operator"
    ADMIN = "admin"


class SecuritySettings(BaseModel):
    """Persisted non-secret administrator security policy."""

    model_config = ConfigDict(extra="ignore")

    auto_lock_minutes: int = Field(default=10, ge=1, le=120)
    allow_operator_history: bool = True


class AuditLogEntry(BaseModel):
    """Recorded administrator action stored in SQLite (never contains secrets)."""

    id: Optional[int] = None
    timestamp: datetime = Field(default_factory=datetime.now)
    role: str = UserRole.ADMIN.value
    action: str
    setting_name: str = ""
    previous_value: str = ""
    new_value: str = ""
    details: str = ""
