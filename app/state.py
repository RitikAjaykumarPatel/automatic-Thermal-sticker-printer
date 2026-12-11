"""Shared application state and signal hub across SmartLabel views."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QObject, Signal

from config.settings import SettingsManager
from data_sources import create_data_source
from database.sqlite_db import SQLiteDatabase
from models.colour import ColourResolution
from models.layout import LayoutConfig, StickerLayoutPlan
from models.product import LookupResult, ProductRecord
from models.settings import AppSettings
from printer.printer_manager import PrinterManager
from services.colour_service import ColourService
from services.layout_service import LayoutService
from services.preview_service import PreviewService
from services.print_history_service import PrintHistoryService
from services.product_service import ProductLookupBundle, ProductService


class SmartLabelController(QObject):
    """Coordinates services, active product state, and cross-view synchronization."""

    settings_changed = Signal()
    colours_changed = Signal()
    layout_changed = Signal()
    product_updated = Signal()
    history_updated = Signal()
    navigate_requested = Signal(str)

    def __init__(self, db: Optional[SQLiteDatabase] = None) -> None:
        super().__init__()
        self.db = db or SQLiteDatabase()
        self.settings_manager = SettingsManager(self.db)
        self.settings: AppSettings = self.settings_manager.load()

        self.colour_service = ColourService(self.db)
        self.layout_service = LayoutService()
        self.preview_service = PreviewService()
        self.history_service = PrintHistoryService(self.db)
        self.printer_manager = PrinterManager()

        self.data_source = create_data_source(self.settings)
        self.product_service = ProductService(self.data_source, self.colour_service)

        self.current_lookup: Optional[LookupResult] = None
        self.current_product: Optional[ProductRecord] = None
        self.current_colour: Optional[ColourResolution] = None
        self.current_plan: Optional[StickerLayoutPlan] = None

    def save_settings(self, new_settings: AppSettings) -> None:
        self.settings = new_settings
        self.settings_manager.save(new_settings)
        self.data_source = create_data_source(self.settings)
        self.product_service.set_data_source(self.data_source)
        self.recompute_layout()
        self.settings_changed.emit()

    def update_layout_config(self, layout: LayoutConfig, persist: bool = True) -> None:
        self.settings.layout = layout
        if persist:
            self.settings_manager.save(self.settings)
        self.recompute_layout()
        self.layout_changed.emit()

    def notify_colours_changed(self) -> None:
        if self.current_product is not None:
            self.current_colour = self.colour_service.resolve_colour(
                self.current_product.sticker_code
            )
            self.recompute_layout()
        self.colours_changed.emit()

    def lookup_plan(self, plan_no: str) -> ProductLookupBundle:
        bundle = self.product_service.lookup_product(plan_no)
        self.current_lookup = bundle.lookup
        if bundle.lookup.found and bundle.lookup.product is not None:
            self.current_product = bundle.lookup.product
            self.current_colour = bundle.colour
            self.recompute_layout()
        else:
            self.current_product = None
            self.current_colour = None
            self.current_plan = None
        self.product_updated.emit()
        return bundle

    def clear_current_product(self) -> None:
        self.current_lookup = None
        self.current_product = None
        self.current_colour = None
        self.current_plan = None
        self.product_updated.emit()

    def recompute_layout(self) -> Optional[StickerLayoutPlan]:
        if self.current_product is None or self.current_colour is None:
            self.current_plan = None
            return None
        self.current_plan = self.layout_service.compute_layout(
            product=self.current_product,
            colour=self.current_colour,
            config=self.settings.layout,
        )
        return self.current_plan
