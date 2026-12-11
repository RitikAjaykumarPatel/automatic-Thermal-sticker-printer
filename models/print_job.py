"""Print history job model."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class PrintStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class PrintHistoryEntry(BaseModel):
    """Recorded sticker print job stored in SQLite."""

    id: Optional[int] = None
    plan_no: str
    product_name: str
    sticker_code: str
    quantity: int = Field(..., ge=1)
    printed_at: datetime = Field(default_factory=datetime.now)
    printer_name: str
    data_source: str
    status: PrintStatus
    error_details: Optional[str] = None
    backend_used: Optional[str] = None
