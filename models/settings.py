"""Application, Excel, and ERP configuration models."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from config.constants import DEFAULT_COLUMN_HEADERS
from models.layout import LayoutConfig
from models.printer import PrinterConfig


class DataSourceMode(str, Enum):
    EXCEL = "excel"
    MOCK_ERP = "mock_erp"
    ERP = "erp"


class ERPAuthType(str, Enum):
    NONE = "none"
    API_KEY = "api_key"
    BEARER_TOKEN = "bearer_token"
    BASIC = "basic"


class ExcelConfig(BaseModel):
    """Configuration for Excel worksheet data source."""

    workbook_path: str = ""
    worksheet_name: str = ""
    has_header_row: bool = True
    column_mapping: dict[str, str] = Field(
        default_factory=lambda: dict(DEFAULT_COLUMN_HEADERS)
    )


class ERPFieldMapping(BaseModel):
    """Configurable JSON response key mapping for eCCOUNT ERP."""

    plan_no_field: str = "plan_no"
    product_name_field: str = "product_name"
    sticker_code_field: str = "sticker_code"
    line_1_field: str = "line_1"
    line_2_field: str = "line_2"
    line_3_field: str = "line_3"
    line_4_field: str = "line_4"
    line_5_field: str = "line_5"
    line_6_field: str = "line_6"


class ERPConfig(BaseModel):
    """Configurable adapter settings for the custom local eCCOUNT ERP."""

    server_url: str = ""
    health_endpoint: str = ""
    lookup_endpoint: str = ""
    auth_type: ERPAuthType = ERPAuthType.NONE
    api_key_header: str = "X-API-Key"
    api_key_or_token: str = ""
    username: str = ""
    password: str = ""
    timeout_seconds: float = Field(default=5.0, ge=1.0, le=60.0)
    verify_ssl: bool = True
    field_mapping: ERPFieldMapping = Field(default_factory=ERPFieldMapping)


class AppSettings(BaseModel):
    """Complete persisted SmartLabel application configuration."""

    active_data_source: DataSourceMode = DataSourceMode.EXCEL
    excel: ExcelConfig = Field(default_factory=ExcelConfig)
    erp: ERPConfig = Field(default_factory=ERPConfig)
    printer: PrinterConfig = Field(default_factory=PrinterConfig)
    layout: LayoutConfig = Field(default_factory=LayoutConfig)
    warn_on_duplicate_plan: bool = True
    auto_focus_plan_input: bool = True
    clear_plan_after_print: bool = False
    default_quantity: int = Field(default=1, ge=1, le=10000)
