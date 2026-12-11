"""Application views package."""

from app.views.app_settings_view import AppSettingsView
from app.views.colour_master_view import ColourMasterView
from app.views.dashboard_view import DashboardView
from app.views.data_source_view import DataSourceView
from app.views.designer_view import StickerDesignerView
from app.views.history_view import PrintHistoryView
from app.views.printer_settings_view import PrinterSettingsView

__all__ = [
    "AppSettingsView",
    "ColourMasterView",
    "DashboardView",
    "DataSourceView",
    "PrintHistoryView",
    "PrinterSettingsView",
    "StickerDesignerView",
]
