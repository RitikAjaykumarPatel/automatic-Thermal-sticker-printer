"""Main Operator Dashboard (clean two-column Print Stickers workflow)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.auth_dialogs import ProductSelectionDialog
from app.widgets.sheet_browser_dialog import ConnectedSheetDialog
from app.widgets.status_badge import StatusBadge
from app.widgets.sticker_preview import StickerPreviewWidget
from models.exceptions import SmartLabelError
from models.layout import MissingBarcodePolicy
from models.print_job import PrintHistoryEntry, PrintStatus


class DashboardView(QWidget):
    """Streamlined operator workflow: Search -> Verify Product -> Verify Sticker -> Quantity -> Print."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._bind_signals()
        self._refresh_printers()
        self._update_print_button_state()

    def _build_ui(self) -> None:
        outer_root = QVBoxLayout(self)
        outer_root.setContentsMargins(20, 14, 20, 16)
        outer_root.setSpacing(12)

        # Main two-column layout
        outer = QHBoxLayout()
        outer.setSpacing(18)

        # LEFT COLUMN: Controls
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setMinimumWidth(420)
        left_scroll.setMaximumWidth(510)

        left_container = QWidget()
        left_container.setObjectName("TransparentContainer")
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(14)

        # Card 1: Unified Search
        step1_card = QFrame()
        step1_card.setObjectName("Card")
        s1 = QVBoxLayout(step1_card)
        s1.setContentsMargins(16, 14, 16, 14)
        s1.setSpacing(10)

        s1_hdr = QHBoxLayout()
        s1_title = QLabel("1. Enter Item No. or Product Name")
        s1_title.setObjectName("SectionTitle")
        self._match_badge = StatusBadge("Ready", "neutral")
        s1_hdr.addWidget(s1_title)
        s1_hdr.addStretch(1)
        s1_hdr.addWidget(self._match_badge)
        s1.addLayout(s1_hdr)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self._search_input = QLineEdit()
        self._search_input.setObjectName("SearchInput")
        self._search_input.setPlaceholderText("e.g. 01291 or Cotton Shirt")
        self._search_input.setToolTip("Exact Item No. loads directly. Partial Product Name shows matching products.")
        self._search_btn = QPushButton("Search Product")
        self._search_btn.setObjectName("PrimaryButton")
        self._search_btn.setMinimumHeight(44)
        search_row.addWidget(self._search_input, stretch=1)
        search_row.addWidget(self._search_btn)
        s1.addLayout(search_row)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        self._browse_btn = QPushButton("Browse Catalog")
        self._clear_btn = QPushButton("Clear")
        tools_row.addWidget(self._browse_btn)
        tools_row.addWidget(self._clear_btn)
        tools_row.addStretch(1)
        s1.addLayout(tools_row)

        self._lookup_alert = QLabel("")
        self._lookup_alert.setWordWrap(True)
        self._lookup_alert.setVisible(False)
        s1.addWidget(self._lookup_alert)
        left_layout.addWidget(step1_card)

        # Card 2: Product & Sticker Content (read-only)
        step2_card = QFrame()
        step2_card.setObjectName("Card")
        s2 = QVBoxLayout(step2_card)
        s2.setContentsMargins(16, 14, 16, 14)
        s2.setSpacing(10)

        s2_hdr = QHBoxLayout()
        s2_title = QLabel("2. Product & Sticker Content")
        s2_title.setObjectName("SectionTitle")
        self._line_count_badge = StatusBadge("0 of 6 lines", "neutral")
        s2_hdr.addWidget(s2_title)
        s2_hdr.addStretch(1)
        s2_hdr.addWidget(self._line_count_badge)
        s2.addLayout(s2_hdr)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)

        item_col = QVBoxLayout()
        item_col.setSpacing(3)
        lbl_item = QLabel("ITEM NO.")
        lbl_item.setObjectName("FieldLabel")
        self._item_no_field = QLineEdit()
        self._item_no_field.setReadOnly(True)
        self._item_no_field.setPlaceholderText("—")
        self._item_no_field.setMaximumWidth(135)
        self._item_no_field.setStyleSheet("font-family: Consolas, monospace; font-weight: 700; font-size: 14px;")
        item_col.addWidget(lbl_item)
        item_col.addWidget(self._item_no_field)

        name_col = QVBoxLayout()
        name_col.setSpacing(3)
        lbl_name = QLabel("PRODUCT NAME (READ-ONLY)")
        lbl_name.setObjectName("FieldLabel")
        self._product_name_field = QLineEdit()
        self._product_name_field.setReadOnly(True)
        self._product_name_field.setPlaceholderText("—")
        self._product_name_field.setStyleSheet("font-weight: 700; font-size: 14px;")
        name_col.addWidget(lbl_name)
        name_col.addWidget(self._product_name_field)

        meta_row.addLayout(item_col)
        meta_row.addLayout(name_col, stretch=1)
        s2.addLayout(meta_row)

        # Barcode availability row
        bc_row = QHBoxLayout()
        bc_row.setSpacing(8)
        bc_lbl = QLabel("BARCODE NO.")
        bc_lbl.setObjectName("FieldLabel")
        self._barcode_no_field = QLineEdit()
        self._barcode_no_field.setReadOnly(True)
        self._barcode_no_field.setPlaceholderText("—")
        self._barcode_no_field.setStyleSheet("font-family: Consolas, monospace; font-weight: 700;")
        self._barcode_status_badge = StatusBadge("No Product", "neutral")
        bc_row.addWidget(bc_lbl)
        bc_row.addWidget(self._barcode_no_field, stretch=1)
        bc_row.addWidget(self._barcode_status_badge)
        s2.addLayout(bc_row)

        # Populated sticker lines
        self._lines_container = QVBoxLayout()
        self._lines_container.setSpacing(6)
        ph = QLabel("Line 1 (Header) and populated Lines 2–6 will appear here.")
        ph.setObjectName("PageSubtitle")
        self._lines_container.addWidget(ph)
        s2.addLayout(self._lines_container)
        left_layout.addWidget(step2_card)

        # Card 3: Quantity & Print
        step3_card = QFrame()
        step3_card.setObjectName("Card")
        s3 = QVBoxLayout(step3_card)
        s3.setContentsMargins(16, 14, 16, 14)
        s3.setSpacing(10)

        s3_title = QLabel("3. Quantity & Print")
        s3_title.setObjectName("SectionTitle")
        s3.addWidget(s3_title)

        # Destination printer selection (Operator-safe: no Admin printer settings exposed)
        pr_hdr = QHBoxLayout()
        pr_hdr.setSpacing(8)
        pr_lbl = QLabel("DESTINATION PRINTER")
        pr_lbl.setObjectName("FieldLabel")
        self._printer_status_badge = StatusBadge("Checking...", "neutral")
        pr_hdr.addWidget(pr_lbl)
        pr_hdr.addStretch(1)
        pr_hdr.addWidget(self._printer_status_badge)
        s3.addLayout(pr_hdr)

        pr_row = QHBoxLayout()
        pr_row.setSpacing(8)
        self._printer_combo = QComboBox()
        self._printer_combo.setToolTip("Select destination Windows printer for print jobs.")
        self._refresh_printers_btn = QPushButton("Refresh")
        self._refresh_printers_btn.setToolTip("Re-scan available Windows printers")
        pr_row.addWidget(self._printer_combo, stretch=1)
        pr_row.addWidget(self._refresh_printers_btn)
        s3.addLayout(pr_row)

        self._printer_status_msg = QLabel("")
        self._printer_status_msg.setWordWrap(True)
        self._printer_status_msg.setVisible(False)
        s3.addWidget(self._printer_status_msg)

        qty_row = QHBoxLayout()
        qty_row.setSpacing(12)
        qty_col = QVBoxLayout()
        qty_col.setSpacing(3)
        lbl_qty = QLabel("NUMBER OF STICKERS")
        lbl_qty.setObjectName("FieldLabel")
        self._qty_spin = QSpinBox()
        self._qty_spin.setObjectName("QuantityInput")
        self._qty_spin.setRange(1, 10000)
        self._qty_spin.setValue(1)
        self._qty_spin.setMinimumWidth(115)
        qty_col.addWidget(lbl_qty)
        qty_col.addWidget(self._qty_spin)
        qty_row.addLayout(qty_col)

        self._print_btn = QPushButton("PRINT 1 STICKER")
        self._print_btn.setObjectName("PrimaryButton")
        self._print_btn.setMinimumHeight(54)
        self._print_btn.setEnabled(False)
        qty_row.addWidget(self._print_btn, stretch=1)
        s3.addLayout(qty_row)

        self._print_feedback = QLabel("")
        self._print_feedback.setWordWrap(True)
        self._print_feedback.setVisible(False)
        s3.addWidget(self._print_feedback)
        left_layout.addWidget(step3_card)

        left_layout.addStretch(1)
        left_scroll.setWidget(left_container)
        outer.addWidget(left_scroll)

        # RIGHT COLUMN: Live 100 x 60 mm Monochrome 3-Zone Preview
        self._preview_widget = StickerPreviewWidget(
            preview_service=self._ctrl.preview_service,
            show_designer_controls=False,
            default_show_guides=False,
        )
        outer.addWidget(self._preview_widget, stretch=1)
        outer_root.addLayout(outer, stretch=1)

    def _bind_signals(self) -> None:
        self._search_input.returnPressed.connect(self.perform_search)
        self._search_btn.clicked.connect(self.perform_search)
        self._clear_btn.clicked.connect(self._on_clear)
        self._browse_btn.clicked.connect(self._on_browse_catalog)
        self._qty_spin.valueChanged.connect(self._update_print_button_state)
        self._printer_combo.activated.connect(self._on_operator_printer_selected)
        self._refresh_printers_btn.clicked.connect(self._refresh_printers)
        self._print_btn.clicked.connect(self._on_print_clicked)

        self._ctrl.product_updated.connect(self._refresh_product_ui)
        self._ctrl.layout_changed.connect(self._refresh_preview_only)
        self._ctrl.settings_changed.connect(self._on_settings_changed)

    def focus_search_input(self) -> None:
        self._search_input.setFocus()
        self._search_input.selectAll()

    def load_item_from_external(self, item_no: str, quantity: Optional[int] = None) -> None:
        self._search_input.setText(item_no)
        if quantity is not None and quantity >= 1:
            self._qty_spin.setValue(quantity)
        self.perform_search()

    def _on_browse_catalog(self) -> None:
        dlg = ConnectedSheetDialog(self._ctrl, parent=self)
        dlg.item_selected.connect(self.load_item_from_external)
        dlg.exec()

    def _on_clear(self) -> None:
        self._search_input.clear()
        self._print_feedback.setVisible(False)
        self._ctrl.clear_current_product()
        self.focus_search_input()

    def perform_search(self) -> None:
        query = self._search_input.text().strip()
        self._print_feedback.setVisible(False)
        if not query:
            self._show_lookup_alert("Please enter an Item No. or Product Name.", "warning")
            self._ctrl.clear_current_product()
            return

        if self._ctrl.excel_data_stale_or_failed:
            self._show_lookup_alert(
                "Product data is unavailable because the last Excel reload failed. Ask an administrator to reload Excel Data.",
                "error",
            )
            self._ctrl.clear_current_product()
            return

        try:
            result = self._ctrl.search_product(query)
        except SmartLabelError as exc:
            self._ctrl.clear_current_product()
            self._match_badge.set_status("Data Error", "error")
            self._show_lookup_alert(exc.user_message, "error")
            return
        except Exception as exc:
            self._ctrl.clear_current_product()
            self._match_badge.set_status("Data Error", "error")
            self._show_lookup_alert(f"Could not search product: {exc}", "error")
            return

        # Multiple partial Product Name matches -> present clear selection dialog
        if result.found and result.product is None and len(result.matches) > 1:
            dlg = ProductSelectionDialog(query, result.matches, parent=self)
            if dlg.exec() and dlg.selected_product is not None:
                self._search_input.setText(dlg.selected_product.item_no)
                self._ctrl.select_product(dlg.selected_product)

    def _show_lookup_alert(self, message: str, variant: str) -> None:
        styles = {
            "error": ("#FFDAD6", "#93000A", "#FCA5A5"),
            "warning": ("#FEF3C7", "#78350F", "#FCD34D"),
            "success": ("#DCFCE7", "#14532D", "#86EFAC"),
        }
        bg, fg, border = styles.get(variant, styles["warning"])
        self._lookup_alert.setText(message)
        self._lookup_alert.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 8px; padding: 8px 10px; font-size: 12px; font-weight: 600;"
        )
        self._lookup_alert.setVisible(True)

    def _clear_lines_ui(self) -> None:
        while self._lines_container.count():
            item = self._lines_container.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _refresh_product_ui(self) -> None:
        lookup = self._ctrl.current_lookup
        product = self._ctrl.current_product
        plan = self._ctrl.current_plan
        bc_cfg = self._ctrl.settings.layout.barcode

        self._clear_lines_ui()

        if lookup is None:
            self._match_badge.set_status("Ready", "neutral")
            self._lookup_alert.setVisible(False)
            self._item_no_field.clear()
            self._product_name_field.clear()
            self._barcode_no_field.clear()
            self._barcode_status_badge.set_status("No Product", "neutral")
            self._line_count_badge.set_status("0 of 6 lines", "neutral")
            ph = QLabel("Line 1 (Header) and populated Lines 2–6 will appear here.")
            ph.setObjectName("PageSubtitle")
            self._lines_container.addWidget(ph)
            self._preview_widget.set_plan(None)
            self._update_print_button_state()
            return

        if not lookup.found or product is None:
            self._match_badge.set_status("Not Found", "error")
            self._show_lookup_alert(lookup.error_message or "PRODUCT NOT FOUND", "error")
            self._item_no_field.clear()
            self._product_name_field.setText("PRODUCT NOT FOUND")
            self._barcode_no_field.clear()
            self._barcode_status_badge.set_status("N/A", "neutral")
            self._line_count_badge.set_status("0 of 6 lines", "neutral")
            ph = QLabel("No sticker lines available.")
            ph.setObjectName("PageSubtitle")
            self._lines_container.addWidget(ph)
            self._preview_widget.set_plan(None)
            self._update_print_button_state()
            return

        # Matched product
        self._match_badge.set_status("Product Found", "success")
        self._item_no_field.setText(product.item_no)
        self._product_name_field.setText(product.product_name or "(MISSING PRODUCT NAME)")
        self._barcode_no_field.setText(product.barcode_no or "Not assigned")

        if not bc_cfg.enabled:
            self._barcode_status_badge.set_status("Disabled", "neutral")
        elif product.barcode_status == "valid" and product.barcode_no:
            self._barcode_status_badge.set_status("Barcode Ready", "success")
        elif product.barcode_status == "duplicate":
            self._barcode_status_badge.set_status("Duplicate", "warning")
        elif product.barcode_status == "invalid":
            self._barcode_status_badge.set_status("Invalid Format", "error")
        else:
            self._barcode_status_badge.set_status("Missing Barcode", "warning")

        warnings = list(lookup.warnings)
        if plan and plan.warnings:
            for w in plan.warnings:
                if w not in warnings:
                    warnings.append(w)

        if warnings:
            self._show_lookup_alert(" • ".join(warnings), "warning")
        else:
            self._show_lookup_alert("Product found. Please verify the sticker preview before printing.", "success")

        count = product.populated_count
        self._line_count_badge.set_status(
            f"{count} of 6 lines",
            "success" if count > 0 else "error",
        )

        if not product.populated_lines:
            empty_lbl = QLabel("All sticker lines (Line 1–Line 6) are empty.")
            empty_lbl.setStyleSheet("color: #BA1A1A; font-weight: 600; background: transparent;")
            self._lines_container.addWidget(empty_lbl)
        else:
            for sline in product.populated_lines:
                row_frame = QFrame()
                row_frame.setObjectName("SubCard")
                rl = QHBoxLayout(row_frame)
                rl.setContentsMargins(10, 6, 10, 6)
                rl.setSpacing(10)

                tag_txt = "Header (L1)" if sline.line_number == 1 else f"Line {sline.line_number}"
                tag = StatusBadge(tag_txt, "info" if sline.line_number == 1 else "neutral")
                tag.setFixedWidth(92)
                val_lbl = QLabel(sline.text)
                val_lbl.setStyleSheet("font-weight: 600; color: #1A1B23; background: transparent;")
                val_lbl.setWordWrap(True)
                rl.addWidget(tag)
                rl.addWidget(val_lbl, stretch=1)
                self._lines_container.addWidget(row_frame)

        self._preview_widget.set_plan(plan, barcode_config=bc_cfg)
        self._update_print_button_state()

    def _on_settings_changed(self) -> None:
        self._refresh_printers()
        self._refresh_preview_only()

    def _refresh_printers(self) -> None:
        configured = (self._ctrl.settings.printer.printer_name or "").strip()
        discovered = self._ctrl.printer_manager.discover_printers()

        self._printer_combo.blockSignals(True)
        try:
            self._printer_combo.clear()
            self._printer_combo.addItem("— Select Windows Printer —", "")
            found_configured = False
            for info in discovered:
                tag = " [TSC]" if info.likely_tsc else ""
                self._printer_combo.addItem(f"{info.name}{tag} ({info.status_text})", info.name)
                if configured and info.name == configured:
                    found_configured = True

            if configured and not found_configured:
                # Keep the configured printer selected without silently switching
                self._printer_combo.addItem(f"{configured} (Unavailable / Disconnected)", configured)

            if configured:
                idx = self._printer_combo.findData(configured)
                if idx >= 0:
                    self._printer_combo.setCurrentIndex(idx)
            else:
                self._printer_combo.setCurrentIndex(0)
        finally:
            self._printer_combo.blockSignals(False)

        self._update_printer_status_ui(configured, discovered)

    def _update_printer_status_ui(self, printer_name: str, discovered: Optional[list] = None) -> None:
        p_cfg = self._ctrl.settings.printer
        if not printer_name:
            if p_cfg.simulate_if_no_printer:
                self._printer_status_badge.set_status("Simulation Mode", "warning")
                self._printer_status_msg.setVisible(False)
            else:
                self._printer_status_badge.set_status("No Printer", "warning")
                self._printer_status_msg.setText("No printer selected. Choose an available Windows printer above.")
                self._printer_status_msg.setStyleSheet(
                    "background-color: #FEF3C7; color: #78350F; border: 1px solid #F59E0B; "
                    "border-radius: 6px; padding: 6px 8px; font-size: 12px; font-weight: 600;"
                )
                self._printer_status_msg.setVisible(True)
            return

        printers = discovered if discovered is not None else self._ctrl.printer_manager.discover_printers()
        info = next((p for p in printers if p.name == printer_name), None)
        if info is None:
            self._printer_status_badge.set_status("Unavailable", "error")
            self._printer_status_msg.setText(
                f"Selected printer '{printer_name}' is unavailable or disconnected. "
                "Check the connection or select another printer."
            )
            self._printer_status_msg.setStyleSheet(
                "background-color: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; "
                "border-radius: 6px; padding: 6px 8px; font-size: 12px; font-weight: 600;"
            )
            self._printer_status_msg.setVisible(True)
        elif not info.is_online:
            self._printer_status_badge.set_status(info.status_text, "error")
            self._printer_status_msg.setText(
                f"Selected printer '{printer_name}' is currently {info.status_text}. "
                "Check power, cable, and label media."
            )
            self._printer_status_msg.setStyleSheet(
                "background-color: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; "
                "border-radius: 6px; padding: 6px 8px; font-size: 12px; font-weight: 600;"
            )
            self._printer_status_msg.setVisible(True)
        else:
            self._printer_status_badge.set_status("Ready", "success")
            self._printer_status_msg.setVisible(False)

    def _on_operator_printer_selected(self) -> None:
        selected = str(self._printer_combo.currentData() or "")
        self._ctrl.select_operator_printer(selected)

    def _refresh_preview_only(self) -> None:
        self._preview_widget.set_plan(
            self._ctrl.current_plan,
            barcode_config=self._ctrl.settings.layout.barcode,
        )
        self._update_print_button_state()

    def _update_print_button_state(self) -> None:
        qty = self._qty_spin.value()
        unit = "STICKER" if qty == 1 else "STICKERS"
        self._print_btn.setText(f"PRINT {qty} {unit}")

        product = self._ctrl.current_product
        plan = self._ctrl.current_plan
        bc_cfg = self._ctrl.settings.layout.barcode
        blocked_by_missing_bc = (
            bc_cfg.enabled
            and bc_cfg.missing_policy == MissingBarcodePolicy.BLOCK_PRINT
            and (product is None or product.barcode_status != "valid")
        )
        can_print = (
            product is not None
            and plan is not None
            and bool(product.product_name.strip())
            and product.populated_count > 0
            and qty >= 1
            and not self._ctrl.excel_data_stale_or_failed
            and not blocked_by_missing_bc
        )
        self._print_btn.setEnabled(can_print)

    def _on_print_clicked(self) -> None:
        product = self._ctrl.current_product
        plan = self._ctrl.current_plan
        if product is None or plan is None:
            QMessageBox.warning(self, "Cannot Print", "Search and verify a valid product first.")
            return

        qty = self._qty_spin.value()
        if qty < 1:
            QMessageBox.warning(self, "Invalid Quantity", "Enter a positive number of stickers.")
            return

        bc_cfg = self._ctrl.settings.layout.barcode
        printed_barcode = plan.barcode_zone.data if (plan.barcode_zone and plan.barcode_zone.active) else ""

        if bc_cfg.enabled and not printed_barcode:
            if bc_cfg.missing_policy == MissingBarcodePolicy.BLOCK_PRINT:
                QMessageBox.warning(
                    self,
                    "Barcode Required",
                    f"Item No. '{product.item_no}' has no valid Barcode No. in the product worksheet.\n"
                    "Printing is blocked by administrator policy.",
                )
                return
            reply = QMessageBox.warning(
                self,
                "Missing Barcode Warning",
                f"Item No. '{product.item_no}' has no valid Barcode No. assigned.\n\n"
                "Do you want to print this sticker WITHOUT a barcode?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        if plan.has_overflow:
            reply = QMessageBox.warning(
                self,
                "Layout Warning",
                "Some content exceeds safe 100 × 60 mm bounds:\n\n"
                + "\n".join(f"• {m}" for m in plan.overflow_messages)
                + "\n\nAsk an administrator to adjust Sticker Designer, or proceed anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        p_cfg = self._ctrl.settings.printer
        try:
            self._ctrl.printer_manager.validate_before_print(qty, p_cfg)
        except SmartLabelError as exc:
            self._record_history(
                product=product,
                barcode_no=printed_barcode,
                qty=qty,
                status=PrintStatus.FAILED,
                printer_name=p_cfg.printer_name or "(Unconfigured)",
                error_details=exc.user_message,
            )
            QMessageBox.critical(self, "Printer Unavailable", exc.user_message)
            return

        printer_label = p_cfg.printer_name or "Simulated TSC Printer"
        if p_cfg.confirm_before_print:
            bc_line = f"Barcode No.: {printed_barcode}\n" if printed_barcode else "Barcode No.: None\n"
            confirm = QMessageBox.question(
                self,
                "Confirm Sticker Print",
                f"Item No.: {product.item_no}\n"
                f"Product: {product.product_name}\n"
                f"{bc_line}"
                f"Quantity: {qty} sticker(s)\n"
                f"Printer: {printer_label}\n\n"
                "Proceed to print?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                self._record_history(
                    product=product,
                    barcode_no=printed_barcode,
                    qty=qty,
                    status=PrintStatus.CANCELLED,
                    printer_name=printer_label,
                    error_details="Cancelled by operator.",
                )
                return

        try:
            result = self._ctrl.printer_manager.print_sticker(plan=plan, quantity=qty, config=p_cfg)
            self._record_history(
                product=product,
                barcode_no=printed_barcode,
                qty=qty,
                status=PrintStatus.SUCCESS,
                printer_name=result.printer_name,
                backend_used=result.backend_used,
            )
            self._show_print_feedback(result.message, success=True)
            if self._ctrl.settings.clear_search_after_print:
                self._on_clear()
        except SmartLabelError as exc:
            self._record_history(
                product=product,
                barcode_no=printed_barcode,
                qty=qty,
                status=PrintStatus.FAILED,
                printer_name=printer_label,
                error_details=exc.user_message,
            )
            self._show_print_feedback(exc.user_message, success=False)
            QMessageBox.critical(self, "Printing Failed", exc.user_message)
        except Exception as exc:
            self._record_history(
                product=product,
                barcode_no=printed_barcode,
                qty=qty,
                status=PrintStatus.FAILED,
                printer_name=printer_label,
                error_details=str(exc),
            )
            self._show_print_feedback(f"Unexpected print error: {exc}", success=False)
            QMessageBox.critical(self, "Printing Failed", str(exc))

    def _record_history(
        self,
        product: object,
        barcode_no: str,
        qty: int,
        status: PrintStatus,
        printer_name: str,
        error_details: Optional[str] = None,
        backend_used: Optional[str] = None,
    ) -> None:
        entry = PrintHistoryEntry(
            item_no=product.item_no,  # type: ignore[attr-defined]
            product_name=product.product_name,  # type: ignore[attr-defined]
            barcode_no=barcode_no,
            quantity=qty,
            printed_at=datetime.now(),
            printer_name=printer_name,
            data_source="Excel",
            status=status,
            error_details=error_details,
            backend_used=backend_used,
        )
        self._ctrl.history_service.record_job(entry)
        self._ctrl.history_updated.emit()

    def _show_print_feedback(self, message: str, success: bool) -> None:
        if success:
            self._print_feedback.setStyleSheet(
                "background-color: #DCFCE7; color: #14532D; border: 1px solid #86EFAC; "
                "border-radius: 8px; padding: 8px 10px; font-weight: 600;"
            )
        else:
            self._print_feedback.setStyleSheet(
                "background-color: #FFDAD6; color: #93000A; border: 1px solid #FCA5A5; "
                "border-radius: 8px; padding: 8px 10px; font-weight: 600;"
            )
        self._print_feedback.setText(message)
        self._print_feedback.setVisible(True)
