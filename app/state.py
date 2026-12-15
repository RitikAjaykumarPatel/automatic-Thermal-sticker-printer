"""Shared application state and signal hub across SmartLabel views."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from config.settings import SettingsManager
from data_sources import create_data_source
from database.sqlite_db import SQLiteDatabase
from models.colour import ColourResolution
from models.layout import LayoutConfig, StickerLayoutPlan
from models.product import LookupResult, ProductRecord
from models.settings import AppSettings, DataSourceMode
from printer.printer_manager import PrinterManager
from services.colour_service import ColourService
from services.layout_service import LayoutService
from services.preview_service import PreviewService
from services.print_history_service import PrintHistoryService
from services.product_service import ProductLookupBundle, ProductService

logger = logging.getLogger("smartlabel.controller")


class SmartLabelController(QObject):
    """Coordinates services, active product state, and cross-view synchronization."""

    settings_changed = Signal()
    colours_changed = Signal()
    layout_changed = Signal()
    product_updated = Signal()
    history_updated = Signal()
    workbook_synced = Signal(str)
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

        self._watched_dir: Optional[str] = None
        self._last_workbook_sig: Optional[tuple[int, int]] = None
        self._fs_watcher = QFileSystemWatcher(self)
        self._fs_watcher.directoryChanged.connect(self._on_watched_dir_changed)

        self._sync_debounce = QTimer(self)
        self._sync_debounce.setSingleShot(True)
        self._sync_debounce.setInterval(250)
        self._sync_debounce.timeout.connect(self._check_workbook_updated)

        self._sync_poll_timer = QTimer(self)
        self._sync_poll_timer.setInterval(1500)
        self._sync_poll_timer.timeout.connect(self._check_workbook_updated)

        self._configure_workbook_watcher()

    def save_settings(self, new_settings: AppSettings) -> None:
        self.settings = new_settings
        self.settings_manager.save(new_settings)
        self.data_source = create_data_source(self.settings)
        self.product_service.set_data_source(self.data_source)
        self._configure_workbook_watcher()
        self.recompute_layout()
        self.settings_changed.emit()

    def _workbook_signature(self, path: Path) -> Optional[tuple[int, int]]:
        try:
            if path.is_file():
                st = path.stat()
                return (st.st_mtime_ns, st.st_size)
        except OSError:
            pass
        return None

    def _configure_workbook_watcher(self) -> None:
        if self._watched_dir:
            self._fs_watcher.removePath(self._watched_dir)
            self._watched_dir = None
        self._last_workbook_sig = None

        if self.settings.active_data_source != DataSourceMode.EXCEL:
            self._sync_poll_timer.stop()
            return

        wb_raw = (self.settings.excel.workbook_path or "").strip()
        if not wb_raw:
            self._sync_poll_timer.stop()
            return

        wb_path = Path(wb_raw)
        self._last_workbook_sig = self._workbook_signature(wb_path)
        parent = wb_path.parent
        if parent.is_dir():
            dir_str = str(parent)
            if self._fs_watcher.addPath(dir_str):
                self._watched_dir = dir_str
        self._sync_poll_timer.start()

    def _on_watched_dir_changed(self, _path: str) -> None:
        if not self._sync_debounce.isActive():
            self._sync_debounce.start()

    def _check_workbook_updated(self) -> None:
        if self.settings.active_data_source != DataSourceMode.EXCEL:
            return
        wb_raw = (self.settings.excel.workbook_path or "").strip()
        if not wb_raw:
            return
        sig = self._workbook_signature(Path(wb_raw))
        if sig is not None and sig != self._last_workbook_sig:
            self._last_workbook_sig = sig
            self.sync_active_source(reason="auto")

    def sync_active_source(self, reason: str = "manual") -> bool:
        """Reload active Plan No. from the connected data source and notify listeners."""
        plan_no = (
            self.current_lookup.plan_no
            if self.current_lookup is not None and self.current_lookup.plan_no
            else ""
        )
        if plan_no:
            try:
                self.lookup_plan(plan_no)
            except Exception as exc:
                logger.warning("Failed to sync Plan No. '%s' (%s): %s", plan_no, reason, exc)
                return False
        stamp = datetime.now().strftime("%H:%M:%S")
        self.workbook_synced.emit(stamp)
        return True

    def open_connected_workbook(self) -> Path:
        """Open the configured Excel workbook in the default spreadsheet application."""
        wb_raw = (self.settings.excel.workbook_path or "").strip()
        if not wb_raw:
            raise FileNotFoundError("No Excel workbook is currently configured.")
        wb_path = Path(wb_raw)
        if not wb_path.is_file():
            raise FileNotFoundError(f"Excel workbook not found: {wb_path}")
        opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(wb_path.resolve())))
        if not opened:
            raise OSError(f"Could not launch spreadsheet application for '{wb_path}'.")
        return wb_path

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
