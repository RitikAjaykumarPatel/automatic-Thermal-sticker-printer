"""Shared application state, role-based access enforcement, and signal hub."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from config.settings import SettingsManager
from data_sources import ExcelDataSource, create_data_source
from database.sqlite_db import SQLiteDatabase
from models.auth import UserRole
from models.exceptions import AuthorizationError, ExcelReloadError
from models.layout import BarcodeConfig, LayoutConfig, StickerLayoutPlan
from models.product import ExcelValidationReport, LookupResult, ProductRecord
from models.settings import AppSettings, ThemeMode
from printer.printer_manager import PrinterManager
from services.audit_service import AuditService
from services.auth_service import AuthService
from services.barcode_service import BarcodeService
from services.layout_service import LayoutService
from services.preview_service import PreviewService
from services.print_history_service import PrintHistoryService
from services.product_service import ProductService

logger = logging.getLogger("smartlabel.controller")


class SmartLabelController(QObject):
    """Coordinates services, RBAC enforcement, audit logging, and cross-view sync."""

    settings_changed = Signal()
    layout_changed = Signal()
    product_updated = Signal()
    history_updated = Signal()
    audit_updated = Signal()
    role_changed = Signal(str)
    lock_countdown_updated = Signal(int)
    excel_reloaded = Signal(bool, str)
    theme_changed = Signal(str)

    def __init__(self, db: Optional[SQLiteDatabase] = None) -> None:
        super().__init__()
        self.db = db or SQLiteDatabase()
        self.settings_manager = SettingsManager(self.db)
        self.settings: AppSettings = self.settings_manager.load()

        self.auth_service = AuthService(
            self.db,
            auto_lock_minutes=self.settings.security.auto_lock_minutes,
        )
        self.audit_service = AuditService(self.db)
        self.barcode_service = BarcodeService()
        self.layout_service = LayoutService()
        self.preview_service = PreviewService(self.barcode_service)
        self.history_service = PrintHistoryService(self.db)
        self.printer_manager = PrinterManager(
            # Pass shared preview service implicitly via TSCPrinter/WindowsDriverPrinter
        )
        self.printer_manager._tsc._preview = self.preview_service  # noqa: SLF001
        self.printer_manager._windows._preview = self.preview_service  # noqa: SLF001

        self.data_source: ExcelDataSource = create_data_source(self.settings)
        self.product_service = ProductService(self.data_source)

        self.current_lookup: Optional[LookupResult] = None
        self.current_product: Optional[ProductRecord] = None
        self.current_plan: Optional[StickerLayoutPlan] = None
        self.last_validation_report: Optional[ExcelValidationReport] = None
        self.excel_data_stale_or_failed: bool = False

        # Inactivity auto-lock countdown timer
        self._lock_timer = QTimer(self)
        self._lock_timer.setInterval(1000)
        self._lock_timer.timeout.connect(self._on_lock_tick)
        self._lock_timer.start()

        # Perform initial non-destructive load if workbook path already configured
        if (self.settings.excel.workbook_path or "").strip():
            self._silent_startup_load()

    def _silent_startup_load(self) -> None:
        try:
            report = self.data_source.reload_and_validate()
            self.last_validation_report = report
            self.excel_data_stale_or_failed = not report.ok
        except Exception as exc:
            logger.warning("Initial Excel load failed on startup: %s", exc)
            self.last_validation_report = self.data_source.get_last_validation_report()
            self.excel_data_stale_or_failed = True

    def _on_lock_tick(self) -> None:
        was_admin = self.auth_service._role == UserRole.ADMIN  # noqa: SLF001
        if was_admin:
            locked_now = self.auth_service.check_auto_lock()
            if locked_now:
                self.audit_service.record(
                    action="Admin Auto-Locked",
                    details="Session locked automatically after inactivity timeout.",
                )
                self.audit_updated.emit()
                self.role_changed.emit(UserRole.OPERATOR.value)
                self.lock_countdown_updated.emit(0)
            else:
                self.lock_countdown_updated.emit(self.auth_service.remaining_lock_seconds())

    def unlock_admin(self, password: str) -> bool:
        ok = self.auth_service.unlock_admin(password)
        if ok:
            self.audit_service.record(action="Admin Unlocked", details="Administrator authenticated.")
            self.audit_updated.emit()
            self.role_changed.emit(UserRole.ADMIN.value)
            self.lock_countdown_updated.emit(self.auth_service.remaining_lock_seconds())
        return ok

    def lock_admin(self) -> None:
        if self.auth_service.is_admin:
            self.audit_service.record(action="Admin Locked", details="Session locked manually.")
            self.audit_updated.emit()
        self.auth_service.lock_admin()
        self.role_changed.emit(UserRole.OPERATOR.value)
        self.lock_countdown_updated.emit(0)

    def notify_admin_setup_completed(self) -> None:
        self.audit_service.record(
            action="Admin Password Initialized",
            details="First-time administrator password configured (Argon2id).",
        )
        self.audit_updated.emit()
        self.role_changed.emit(UserRole.ADMIN.value)
        self.lock_countdown_updated.emit(self.auth_service.remaining_lock_seconds())

    def touch_admin_activity(self) -> None:
        self.auth_service.touch_activity()

    def change_admin_password(self, current_password: str, new_password: str) -> None:
        self.auth_service.change_admin_password(current_password, new_password)
        self.audit_service.record(
            action="Admin Password Changed",
            details="Administrator password updated successfully.",
        )
        self.audit_updated.emit()

    def save_settings(self, new_settings: AppSettings, audit_action: str = "Settings Updated") -> None:
        self.auth_service.require_admin(audit_action)
        prev = self.settings
        self.settings = new_settings
        self.auth_service.set_auto_lock_minutes(new_settings.security.auto_lock_minutes)
        if self.auth_service.is_admin:
            self.auth_service.touch_activity()
            self.lock_countdown_updated.emit(self.auth_service.remaining_lock_seconds())
        self.settings_manager.save(new_settings)

        # Log concise non-secret change summary
        changed_notes: list[str] = []
        if prev.excel.workbook_path != new_settings.excel.workbook_path:
            changed_notes.append(f"workbook='{Path(new_settings.excel.workbook_path).name}'")
        if prev.printer.printer_name != new_settings.printer.printer_name:
            changed_notes.append(f"printer='{new_settings.printer.printer_name}'")
        if prev.security.auto_lock_minutes != new_settings.security.auto_lock_minutes:
            changed_notes.append(
                f"auto_lock={prev.security.auto_lock_minutes}->{new_settings.security.auto_lock_minutes}m"
            )
        if prev.layout.barcode.enabled != new_settings.layout.barcode.enabled:
            changed_notes.append(
                f"barcode_enabled={prev.layout.barcode.enabled}->{new_settings.layout.barcode.enabled}"
            )
        self.audit_service.record(
            action=audit_action,
            details="; ".join(changed_notes) if changed_notes else "Configuration saved.",
        )
        self.audit_updated.emit()

        # Recreate data source cleanly if Excel config or barcode format changed
        self.data_source = create_data_source(self.settings)
        self.product_service.set_data_source(self.data_source)
        self.recompute_layout()
        self.settings_changed.emit()

    def update_layout_config(self, layout: LayoutConfig, persist: bool = True, action: str = "Layout Updated") -> None:
        if persist:
            self.auth_service.require_admin(action)
        prev_bc = self.settings.layout.barcode
        self.settings.layout = layout
        if persist:
            self.settings_manager.save(self.settings)
            self.data_source.set_barcode_format(layout.barcode.format)
            self.audit_service.record(
                action=action,
                setting_name="layout",
                previous_value=f"hdr={prev_bc.zone_width_mm}mm/bc={prev_bc.enabled}",
                new_value=f"hdr={layout.header_height_mm}mm/bc={layout.barcode.enabled}/{layout.barcode.format.value}",
            )
            self.audit_updated.emit()
        self.recompute_layout()
        self.layout_changed.emit()

    def update_barcode_config(self, barcode_cfg: BarcodeConfig, persist: bool = True) -> None:
        self.auth_service.require_admin("Update Barcode Settings")
        prev = self.settings.layout.barcode
        new_layout = self.settings.layout.model_copy(deep=True)
        new_layout.barcode = barcode_cfg
        self.settings.layout = new_layout
        if persist:
            self.settings_manager.save(self.settings)
            self.data_source.set_barcode_format(barcode_cfg.format)
            self.audit_service.record(
                action="Barcode Settings Updated",
                setting_name="barcode",
                previous_value=f"enabled={prev.enabled}, fmt={prev.format.value}, rot={prev.rotation.value}, w={prev.zone_width_mm}mm",
                new_value=f"enabled={barcode_cfg.enabled}, fmt={barcode_cfg.format.value}, rot={barcode_cfg.rotation.value}, w={barcode_cfg.zone_width_mm}mm",
            )
            self.audit_updated.emit()
        self.recompute_layout()
        self.layout_changed.emit()
        self.settings_changed.emit()

    def reload_excel_data(self) -> ExcelValidationReport:
        """Reload Excel data from the admin screen."""
        self.auth_service.require_admin("Reload Excel Data")
        return self._reload_excel_data_snapshot()

    def refresh_excel_data(self) -> ExcelValidationReport:
        """Refresh the configured workbook data without changing its source or mapping."""
        return self._reload_excel_data_snapshot()

    def _reload_excel_data_snapshot(self) -> ExcelValidationReport:
        """Load and validate the configured workbook, clearing stale product data on failure."""
        try:
            report = self.data_source.reload_and_validate()
        except ExcelReloadError as exc:
            self.last_validation_report = self.data_source.get_last_validation_report()
            self.excel_data_stale_or_failed = True
            self.clear_current_product()
            self.audit_service.record(
                action="Excel Reload Failed",
                details=exc.user_message,
            )
            self.audit_updated.emit()
            self.excel_reloaded.emit(False, exc.user_message)
            raise

        self.last_validation_report = report
        if not report.ok:
            self.excel_data_stale_or_failed = True
            self.clear_current_product()
            msg = report.error_message or "Excel validation failed."
            self.audit_service.record(action="Excel Reload Failed", details=msg)
            self.audit_updated.emit()
            self.excel_reloaded.emit(False, msg)
            return report

        self.excel_data_stale_or_failed = False
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.settings.excel.last_successful_reload = stamp
        self.settings_manager.save(self.settings)

        # Refresh currently selected Item No. if one is loaded
        if self.current_product is not None:
            refreshed = self.data_source.search(self.current_product.item_no)
            if refreshed.found and refreshed.product is not None:
                self.current_lookup = refreshed
                self.current_product = refreshed.product
                self.recompute_layout()
                self.product_updated.emit()
            else:
                self.clear_current_product()

        summary = (
            f"Reloaded {report.product_count} item(s), "
            f"{report.matched_barcode_count} matched barcode(s), "
            f"{report.error_count} error(s), {report.warning_count} warning(s)."
        )
        self.audit_service.record(action="Excel Reloaded", details=summary)
        self.audit_updated.emit()
        self.excel_reloaded.emit(True, stamp)
        self.settings_changed.emit()
        return report

    def open_connected_workbook(self) -> Path:
        """Open the configured Excel workbook externally in Microsoft Excel (Admin only)."""
        self.auth_service.require_admin("Open Excel File")
        wb_raw = (self.settings.excel.workbook_path or "").strip()
        if not wb_raw:
            raise FileNotFoundError("No Excel workbook is currently configured.")
        wb_path = Path(wb_raw)
        if not wb_path.is_file():
            raise FileNotFoundError(f"Excel workbook not found: {wb_path}")
        opened = QDesktopServices.openUrl(QUrl.fromLocalFile(str(wb_path.resolve())))
        if not opened:
            raise OSError(f"Could not launch spreadsheet application for '{wb_path}'.")
        self.audit_service.record(action="Excel Opened Externally", details=wb_path.name)
        self.audit_updated.emit()
        return wb_path

    def search_product(self, query: str) -> LookupResult:
        """Search by exact Item No. or partial Product Name."""
        result = self.product_service.search(query)
        if result.found and result.product is not None:
            self.current_lookup = result
            self.current_product = result.product
            self.recompute_layout()
            self.product_updated.emit()
        elif result.found and len(result.matches) > 1:
            # Multiple matches — caller opens selection dialog; do not change current product yet
            return result
        else:
            self.current_lookup = result
            self.current_product = None
            self.current_plan = None
            self.product_updated.emit()
        return result

    def select_product(self, product: ProductRecord) -> None:
        """Load a specific product selected from a multi-match dialog or browser."""
        self.current_lookup = LookupResult(
            found=True,
            query=product.item_no,
            item_no=product.item_no,
            product=product,
            matches=[product],
            duplicate_count=1,
            warnings=list(product.warnings),
            source_name=product.source_name,
        )
        self.current_product = product
        self.recompute_layout()
        self.product_updated.emit()

    def clear_current_product(self) -> None:
        self.current_lookup = None
        self.current_product = None
        self.current_plan = None
        self.product_updated.emit()

    def recompute_layout(self) -> Optional[StickerLayoutPlan]:
        if self.current_product is None:
            self.current_plan = None
            return None
        self.current_plan = self.layout_service.compute_layout(
            product=self.current_product,
            config=self.settings.layout,
        )
        return self.current_plan

    def select_operator_printer(self, printer_name: str) -> None:
        """Allow Operator to switch destination printer without changing Admin printer settings."""
        prev_name = self.settings.printer.printer_name
        clean_name = printer_name.strip()
        if prev_name == clean_name:
            return
        self.settings.printer.printer_name = clean_name
        self.settings_manager.save(self.settings)
        self.audit_service.record(
            action="Operator Printer Changed",
            setting_name="printer.printer_name",
            previous_value=prev_name or "(None)",
            new_value=clean_name or "(None)",
        )
        self.audit_updated.emit()
        self.settings_changed.emit()

    def set_theme_mode(self, mode: ThemeMode) -> None:
        """Persist and broadcast global Light/Dark/Auto theme mode (never changes sticker output)."""
        if self.settings.theme_mode == mode:
            self.theme_changed.emit(mode.value)
            return
        self.settings.theme_mode = mode
        self.settings_manager.save(self.settings)
        self.theme_changed.emit(mode.value)

    def require_admin_role(self, action: str) -> None:
        """Public helper for views to confirm role enforcement."""
        self.auth_service.require_admin(action)
