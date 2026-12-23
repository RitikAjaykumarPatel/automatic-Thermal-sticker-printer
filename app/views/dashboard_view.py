"""Operator Print Stickers screen with balanced two-column responsive layout."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.theme import get_alert_colors
from app.widgets.auth_dialogs import ProductSelectionDialog
from app.widgets.sheet_browser_dialog import ConnectedSheetDialog
from app.widgets.status_badge import StatusBadge
from app.widgets.sticker_preview import StickerPreviewWidget
from models.exceptions import SmartLabelError
from models.layout import MissingBarcodePolicy
from models.print_job import PrintHistoryEntry, PrintStatus


class DashboardView(QWidget):
    """Two-column Operator layout:

    Left (50% Operator section, independently scrollable when needed):
      - Product Search
      - Product Details
      - Sticker Content, Barcode Status, and Reload Mapping

    Right (50%, vertically split into Live Sticker Preview and Print Controls):
      - Upper: Live 100 x 60 mm Sticker Preview
      - Lower: Printer selection, Quantity input, and Print button
    """

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._last_lookup_variant: str = "neutral"
        self._last_printer_variant: str = "neutral"
        self._last_print_ok: Optional[bool] = None
        self._build_ui()
        self._bind_signals()
        self._refresh_printers()
        self._update_print_button_state()
        self._apply_responsive_dimensions()

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 14)
        outer.setSpacing(14)

        # ------------------------------------------------------------------
        # LEFT: Operator section (independently scrollable if content exceeds height)
        # ------------------------------------------------------------------
        self._left_scroll = QScrollArea()
        self._left_scroll.setWidgetResizable(True)
        self._left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._left_scroll.setMinimumWidth(0)
        self._left_scroll.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Expanding,
        )

        left_container = QWidget()
        left_container.setObjectName("TransparentContainer")
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(12)

        # Product Search Card
        search_card = QFrame()
        search_card.setObjectName("Card")
        sc = QVBoxLayout(search_card)
        sc.setContentsMargins(16, 14, 16, 14)
        sc.setSpacing(10)

        sc_hdr = QHBoxLayout()
        sc_title = QLabel("Product Search")
        sc_title.setObjectName("SectionTitle")
        self._match_badge = StatusBadge("Ready", "neutral")
        sc_hdr.addWidget(sc_title)
        sc_hdr.addStretch(1)
        sc_hdr.addWidget(self._match_badge)
        sc.addLayout(sc_hdr)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self._search_input = QLineEdit()
        self._search_input.setObjectName("SearchInput")
        self._search_input.setPlaceholderText("Item No. or Product Name...")
        self._search_input.setToolTip("Exact Item No. loads directly. Partial Product Name shows matching products.")
        self._search_btn = QPushButton("Search")
        self._search_btn.setObjectName("PrimaryButton")
        self._search_btn.setMinimumHeight(40)
        search_row.addWidget(self._search_input, stretch=1)
        search_row.addWidget(self._search_btn)
        sc.addLayout(search_row)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        self._browse_btn = QPushButton("Browse Catalog")
        self._clear_btn = QPushButton("Clear")
        tools_row.addWidget(self._browse_btn)
        tools_row.addWidget(self._clear_btn)
        tools_row.addStretch(1)
        sc.addLayout(tools_row)

        self._lookup_alert = QLabel("")
        self._lookup_alert.setWordWrap(True)
        self._lookup_alert.setVisible(False)
        sc.addWidget(self._lookup_alert)
        left_layout.addWidget(search_card)

        # Product Details & Sticker Content Card
        details_card = QFrame()
        details_card.setObjectName("Card")
        dc = QVBoxLayout(details_card)
        dc.setContentsMargins(16, 14, 16, 14)
        dc.setSpacing(10)

        dc_hdr = QHBoxLayout()
        dc_title = QLabel("Product Details")
        dc_title.setObjectName("SectionTitle")
        self._line_count_badge = StatusBadge("0 of 6 lines", "neutral")
        dc_hdr.addWidget(dc_title)
        dc_hdr.addStretch(1)
        dc_hdr.addWidget(self._line_count_badge)
        dc.addLayout(dc_hdr)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)

        item_col = QVBoxLayout()
        item_col.setSpacing(3)
        lbl_item = QLabel("ITEM NO.")
        lbl_item.setObjectName("FieldLabel")
        self._item_no_field = QLineEdit()
        self._item_no_field.setObjectName("MonoInput")
        self._item_no_field.setReadOnly(True)
        self._item_no_field.setPlaceholderText("—")
        self._item_no_field.setMaximumWidth(130)
        item_col.addWidget(lbl_item)
        item_col.addWidget(self._item_no_field)

        name_col = QVBoxLayout()
        name_col.setSpacing(3)
        lbl_name = QLabel("PRODUCT NAME")
        lbl_name.setObjectName("FieldLabel")
        self._product_name_field = QLineEdit()
        self._product_name_field.setObjectName("BoldInput")
        self._product_name_field.setReadOnly(True)
        self._product_name_field.setPlaceholderText("—")
        name_col.addWidget(lbl_name)
        name_col.addWidget(self._product_name_field)

        meta_row.addLayout(item_col)
        meta_row.addLayout(name_col, stretch=1)
        dc.addLayout(meta_row)

        # Barcode Status block
        bc_box = QFrame()
        bc_box.setObjectName("SubCard")
        bc_outer = QVBoxLayout(bc_box)
        bc_outer.setContentsMargins(10, 8, 10, 8)
        bc_outer.setSpacing(5)

        bc_hdr = QHBoxLayout()
        bc_lbl = QLabel("BARCODE STATUS")
        bc_lbl.setObjectName("FieldLabel")
        self._barcode_status_badge = StatusBadge("No Product", "neutral")
        bc_hdr.addWidget(bc_lbl)
        bc_hdr.addStretch(1)
        bc_hdr.addWidget(self._barcode_status_badge)
        bc_outer.addLayout(bc_hdr)

        self._barcode_no_field = QLineEdit()
        self._barcode_no_field.setObjectName("MonoInput")
        self._barcode_no_field.setReadOnly(True)
        self._barcode_no_field.setPlaceholderText("Assigned Barcode No. will appear here")
        bc_outer.addWidget(self._barcode_no_field)
        dc.addWidget(bc_box)

        # Populated sticker lines
        lines_lbl = QLabel("STICKER TEXT")
        lines_lbl.setObjectName("FieldLabel")
        dc.addWidget(lines_lbl)

        self._lines_container = QVBoxLayout()
        self._lines_container.setSpacing(6)
        ph = QLabel("Line 1 (Header) and populated Lines 2–6 will appear here.")
        ph.setObjectName("PageSubtitle")
        ph.setWordWrap(True)
        self._lines_container.addWidget(ph)
        dc.addLayout(self._lines_container)

        left_layout.addWidget(details_card)
        reload_row = QHBoxLayout()
        self._reload_mapping_btn = QPushButton("Reload Mapping")
        self._reload_mapping_btn.setObjectName("PrimaryButton")
        self._reload_mapping_btn.setMinimumHeight(40)
        self._reload_mapping_btn.setToolTip(
            "Fetch updated product and barcode data from the configured workbook without changing its mapping."
        )
        reload_row.addWidget(self._reload_mapping_btn)
        reload_row.addStretch(1)
        left_layout.addLayout(reload_row)
        left_layout.addStretch(1)

        self._left_scroll.setWidget(left_container)
        outer.addWidget(self._left_scroll, stretch=1)

        # ------------------------------------------------------------------
        # RIGHT: Live Sticker Preview + Print Controls
        # ------------------------------------------------------------------
        self._right_panel = QWidget()
        self._right_panel.setObjectName("TransparentContainer")
        self._right_panel.setMinimumWidth(0)
        self._right_panel.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Expanding,
        )
        right_layout = QVBoxLayout(self._right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(12)

        # Upper: Live Sticker Preview (receives remaining majority of vertical space)
        self._preview_widget = StickerPreviewWidget(
            preview_service=self._ctrl.preview_service,
            show_designer_controls=False,
            default_show_guides=False,
            auto_fit_viewport=True,
        )
        self._preview_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        right_layout.addWidget(self._preview_widget, stretch=1)

        # Lower: Print Controls (compact, always visible, never overlaps preview)
        self._print_controls_card = QFrame()
        self._print_controls_card.setObjectName("Card")
        self._print_controls_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        pc = QVBoxLayout(self._print_controls_card)
        pc.setContentsMargins(16, 12, 16, 12)
        pc.setSpacing(8)

        pc_hdr = QHBoxLayout()
        pc_title = QLabel("Print Controls")
        pc_title.setObjectName("SectionTitle")
        self._printer_status_badge = StatusBadge("Checking...", "neutral")
        pc_hdr.addWidget(pc_title)
        pc_hdr.addStretch(1)
        pc_hdr.addWidget(self._printer_status_badge)
        pc.addLayout(pc_hdr)

        # Destination printer selector + status message
        pr_row = QHBoxLayout()
        pr_row.setSpacing(8)
        pr_lbl = QLabel("PRINTER")
        pr_lbl.setObjectName("FieldLabel")
        pr_lbl.setFixedWidth(56)
        self._printer_combo = QComboBox()
        self._printer_combo.setToolTip("Select an installed Windows printer driver for subsequent print jobs.")
        self._refresh_printers_btn = QPushButton("Refresh")
        self._refresh_printers_btn.setToolTip("Re-scan available Windows printers")
        pr_row.addWidget(pr_lbl)
        pr_row.addWidget(self._printer_combo, stretch=1)
        pr_row.addWidget(self._refresh_printers_btn)
        pc.addLayout(pr_row)

        self._printer_status_msg = QLabel("")
        self._printer_status_msg.setWordWrap(True)
        self._printer_status_msg.setVisible(False)
        pc.addWidget(self._printer_status_msg)

        # Quantity & Print button row
        action_row = QHBoxLayout()
        action_row.setSpacing(12)

        qty_wrap = QHBoxLayout()
        qty_wrap.setSpacing(8)
        lbl_qty = QLabel("QUANTITY")
        lbl_qty.setObjectName("FieldLabel")
        self._qty_spin = QSpinBox()
        self._qty_spin.setObjectName("QuantityInput")
        self._qty_spin.setRange(1, 10000)
        self._qty_spin.setValue(1)
        self._qty_spin.setMinimumWidth(112)
        qty_wrap.addWidget(lbl_qty)
        qty_wrap.addWidget(self._qty_spin)
        action_row.addLayout(qty_wrap)

        self._print_btn = QPushButton("Print 1 Sticker")
        self._print_btn.setObjectName("PrimaryButton")
        self._print_btn.setMinimumHeight(44)
        self._print_btn.setEnabled(False)
        action_row.addWidget(self._print_btn, stretch=1)
        pc.addLayout(action_row)

        self._print_feedback = QLabel("")
        self._print_feedback.setWordWrap(True)
        self._print_feedback.setVisible(False)
        pc.addWidget(self._print_feedback)

        right_layout.addWidget(self._print_controls_card, stretch=0)
        outer.addWidget(self._right_panel, stretch=1)

    def _apply_responsive_dimensions(self) -> None:
        """Keep print controls visible while the preview uses remaining height."""
        h = max(self.height(), 560)

        self._print_controls_card.adjustSize()
        natural_ctrl_h = max(142, self._print_controls_card.sizeHint().height())
        max_ctrl_h = max(142, int(h * 0.36))
        self._print_controls_card.setMaximumHeight(max_ctrl_h)
        if natural_ctrl_h <= max_ctrl_h:
            self._print_controls_card.setMinimumHeight(natural_ctrl_h)
        else:
            self._print_controls_card.setMinimumHeight(max_ctrl_h)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._apply_responsive_dimensions()

    def refresh_theme_styles(self) -> None:
        self._preview_widget.refresh_theme_styles()
        if self._lookup_alert.isVisible():
            self._show_lookup_alert(self._lookup_alert.text(), self._last_lookup_variant)
        if self._printer_status_msg.isVisible():
            self._style_banner(self._printer_status_msg, self._last_printer_variant)
        if self._print_feedback.isVisible() and self._last_print_ok is not None:
            self._show_print_feedback(self._print_feedback.text(), self._last_print_ok)

    def _style_banner(self, label: QLabel, variant: str) -> None:
        bg, fg, border = get_alert_colors(variant)
        label.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 8px; padding: 6px 10px; font-size: 12px; font-weight: 600;"
        )

    def _bind_signals(self) -> None:
        self._search_input.returnPressed.connect(self.perform_search)
        self._search_btn.clicked.connect(self.perform_search)
        self._clear_btn.clicked.connect(self._on_clear)
        self._browse_btn.clicked.connect(self._on_browse_catalog)
        self._reload_mapping_btn.clicked.connect(self._on_reload_mapping_clicked)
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
        self._last_print_ok = None
        self._ctrl.clear_current_product()
        self._apply_responsive_dimensions()
        self.focus_search_input()

    def _on_reload_mapping_clicked(self) -> None:
        try:
            report = self._ctrl.refresh_excel_data()
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Excel Reload Failed", exc.user_message)
            return

        if not report.ok:
            QMessageBox.warning(
                self,
                "Mapping Reload Failed",
                report.error_message or "Excel validation failed. Check the configured workbook.",
            )
            return

        QMessageBox.information(
            self,
            "Mapping Reloaded",
            f"Loaded {report.product_count} product(s) from the configured Excel workbook.",
        )

    def perform_search(self) -> None:
        query = self._search_input.text().strip()
        self._print_feedback.setVisible(False)
        self._last_print_ok = None
        if not query:
            self._show_lookup_alert("Please enter an Item No. or Product Name.", "warning")
            self._ctrl.clear_current_product()
            return

        if self._ctrl.excel_data_stale_or_failed:
            self._show_lookup_alert(
                "Product data is unavailable because the last Excel reload failed. Use Reload Mapping below Product Details, or ask an administrator to check the Excel configuration.",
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

        if result.found and result.product is None and len(result.matches) > 1:
            dlg = ProductSelectionDialog(query, result.matches, parent=self)
            if dlg.exec() and dlg.selected_product is not None:
                self._search_input.setText(dlg.selected_product.item_no)
                self._ctrl.select_product(dlg.selected_product)

    def _show_lookup_alert(self, message: str, variant: str) -> None:
        self._last_lookup_variant = variant
        self._lookup_alert.setText(message)
        self._style_banner(self._lookup_alert, variant)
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
            ph.setWordWrap(True)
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

        self._match_badge.set_status("Found", "success")
        self._item_no_field.setText(product.item_no)
        self._product_name_field.setText(product.product_name or "(MISSING PRODUCT NAME)")
        self._barcode_no_field.setText(product.barcode_no or "Not assigned")

        if not bc_cfg.enabled:
            self._barcode_status_badge.set_status("Disabled", "neutral")
        elif product.barcode_status == "valid" and product.barcode_no:
            self._barcode_status_badge.set_status("Ready", "success")
        elif product.barcode_status == "duplicate":
            self._barcode_status_badge.set_status("Duplicate", "warning")
        elif product.barcode_status == "invalid":
            self._barcode_status_badge.set_status("Invalid", "error")
        else:
            self._barcode_status_badge.set_status("Missing", "warning")

        warnings = list(lookup.warnings)
        if plan and plan.warnings:
            for w in plan.warnings:
                if w not in warnings:
                    warnings.append(w)

        if warnings:
            self._show_lookup_alert(" • ".join(warnings), "warning")
        else:
            self._show_lookup_alert("Product loaded. Verify the live preview before printing.", "success")

        count = product.populated_count
        self._line_count_badge.set_status(
            f"{count} of 6 lines",
            "success" if count > 0 else "error",
        )

        if not product.populated_lines:
            empty_lbl = QLabel("All sticker lines (Line 1–Line 6) are empty.")
            empty_lbl.setObjectName("ErrorText")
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
                val_lbl.setObjectName("LineContentText")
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
                self._printer_combo.addItem(f"{info.name} ({info.status_text})", info.name)
                if configured and info.name == configured:
                    found_configured = True

            if configured and not found_configured:
                # Never silently switch away from the selected printer
                self._printer_combo.addItem(f"{configured} (Unavailable)", configured)

            if configured:
                idx = self._printer_combo.findData(configured)
                if idx >= 0:
                    self._printer_combo.setCurrentIndex(idx)
            else:
                self._printer_combo.setCurrentIndex(0)
        finally:
            self._printer_combo.blockSignals(False)

        self._update_printer_status_ui(configured, discovered)
        self._apply_responsive_dimensions()

    def _update_printer_status_ui(self, printer_name: str, discovered: Optional[list] = None) -> None:
        p_cfg = self._ctrl.settings.printer
        if not printer_name:
            if p_cfg.simulate_if_no_printer:
                self._printer_status_badge.set_status("Simulation", "warning")
                self._printer_status_msg.setVisible(False)
            else:
                self._printer_status_badge.set_status("No Printer", "warning")
                self._last_printer_variant = "warning"
                self._printer_status_msg.setText("Select an available Windows printer above.")
                self._style_banner(self._printer_status_msg, "warning")
                self._printer_status_msg.setVisible(True)
            return

        printers = discovered if discovered is not None else self._ctrl.printer_manager.discover_printers()
        info = next((p for p in printers if p.name == printer_name), None)
        if info is None:
            self._printer_status_badge.set_status("Unavailable", "error")
            self._last_printer_variant = "error"
            self._printer_status_msg.setText(
                f"Selected printer '{printer_name}' is unavailable or disconnected."
            )
            self._style_banner(self._printer_status_msg, "error")
            self._printer_status_msg.setVisible(True)
        elif not info.is_online:
            self._printer_status_badge.set_status(info.status_text, "error")
            self._last_printer_variant = "error"
            self._printer_status_msg.setText(
                f"Printer '{printer_name}' is currently {info.status_text}."
            )
            self._style_banner(self._printer_status_msg, "error")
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
        unit = "Sticker" if qty == 1 else "Stickers"
        self._print_btn.setText(f"Print {qty} {unit}")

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
                    f"Item No. '{product.item_no}' has no valid Barcode No. in Product Master.\n"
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

        printer_label = p_cfg.printer_name or "Simulated Thermal Printer"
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
        self._last_print_ok = success
        self._style_banner(self._print_feedback, "success" if success else "error")
        self._print_feedback.setText(message)
        self._print_feedback.setVisible(True)
        self._apply_responsive_dimensions()
