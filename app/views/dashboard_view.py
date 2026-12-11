"""Main Operator Dashboard (two-column Product Operations + Live Preview)."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
from app.widgets.status_badge import StatusBadge
from app.widgets.sticker_preview import StickerPreviewWidget
from models.exceptions import SmartLabelError
from models.print_job import PrintHistoryEntry, PrintStatus
from models.printer import MonochromePrintMode


class DashboardView(QWidget):
    """Streamlined operator workflow: Plan No -> Verify -> Preview -> Quantity -> Print."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._bind_signals()
        self._refresh_source_banner()
        self._update_print_button_state()

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(18)

        # LEFT COLUMN: Product Operations (scrollable for smaller screens)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setMinimumWidth(420)
        left_scroll.setMaximumWidth(520)

        left_container = QWidget()
        left_container.setStyleSheet("background: transparent;")
        left_layout = QVBoxLayout(left_container)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(14)

        # Data source & printer quick status strip
        self._env_card = QFrame()
        self._env_card.setObjectName("SubCard")
        env_layout = QHBoxLayout(self._env_card)
        env_layout.setContentsMargins(12, 8, 12, 8)
        self._source_badge = StatusBadge("Excel Mode", "info")
        self._printer_status_label = QLabel("Printer: Not selected")
        self._printer_status_label.setObjectName("PageSubtitle")
        env_layout.addWidget(self._source_badge)
        env_layout.addWidget(self._printer_status_label, stretch=1)
        left_layout.addWidget(self._env_card)

        # STEP 1: Enter Plan No.
        step1_card = QFrame()
        step1_card.setObjectName("Card")
        s1 = QVBoxLayout(step1_card)
        s1.setContentsMargins(16, 14, 16, 14)
        s1.setSpacing(10)

        s1_hdr = QHBoxLayout()
        s1_title = QLabel("1. Enter Plan No.")
        s1_title.setObjectName("SectionTitle")
        self._match_badge = StatusBadge("Awaiting Plan No.", "neutral")
        s1_hdr.addWidget(s1_title)
        s1_hdr.addStretch(1)
        s1_hdr.addWidget(self._match_badge)
        s1.addLayout(s1_hdr)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self._plan_input = QLineEdit()
        self._plan_input.setObjectName("PlanInput")
        self._plan_input.setPlaceholderText("e.g. 01291 (press Enter)")
        self._plan_input.setToolTip("Enter exact Plan No. (leading zeros preserved) and press Enter.")
        self._search_btn = QPushButton("Lookup")
        self._search_btn.setMinimumHeight(42)
        self._clear_btn = QPushButton("Clear")
        self._clear_btn.setMinimumHeight(42)
        search_row.addWidget(self._plan_input, stretch=1)
        search_row.addWidget(self._search_btn)
        search_row.addWidget(self._clear_btn)
        s1.addLayout(search_row)

        # Alert banner for NOT FOUND / Duplicate / Errors
        self._lookup_alert = QLabel("")
        self._lookup_alert.setWordWrap(True)
        self._lookup_alert.setVisible(False)
        s1.addWidget(self._lookup_alert)
        left_layout.addWidget(step1_card)

        # STEP 2: Verify Product Name & Sticker Code
        step2_card = QFrame()
        step2_card.setObjectName("Card")
        s2 = QVBoxLayout(step2_card)
        s2.setContentsMargins(16, 14, 16, 14)
        s2.setSpacing(10)

        s2_title = QLabel("2. Verify Product & Colour")
        s2_title.setObjectName("SectionTitle")
        s2.addWidget(s2_title)

        lbl_pname = QLabel("PRODUCT NAME (READ-ONLY)")
        lbl_pname.setObjectName("FieldLabel")
        self._product_name_field = QLineEdit()
        self._product_name_field.setReadOnly(True)
        self._product_name_field.setPlaceholderText("—")
        self._product_name_field.setStyleSheet(
            "QLineEdit { font-size: 15px; font-weight: 700; padding: 9px 11px; }"
        )
        s2.addWidget(lbl_pname)
        s2.addWidget(self._product_name_field)

        colour_row = QHBoxLayout()
        colour_row.setSpacing(10)
        code_col = QVBoxLayout()
        code_col.setSpacing(4)
        lbl_scode = QLabel("STICKER CODE")
        lbl_scode.setObjectName("FieldLabel")
        self._sticker_code_field = QLineEdit()
        self._sticker_code_field.setReadOnly(True)
        self._sticker_code_field.setPlaceholderText("—")
        self._sticker_code_field.setMaximumWidth(120)
        code_col.addWidget(lbl_scode)
        code_col.addWidget(self._sticker_code_field)

        swatch_col = QVBoxLayout()
        swatch_col.setSpacing(4)
        lbl_colour = QLabel("HEADER COLOUR (PRE-PRINTED / PREVIEW)")
        lbl_colour.setObjectName("FieldLabel")
        swatch_box = QHBoxLayout()
        self._colour_swatch = QFrame()
        self._colour_swatch.setFixedSize(28, 28)
        self._colour_swatch.setStyleSheet(
            "background-color: #E2E8F0; border: 1px solid #94A3B8; border-radius: 6px;"
        )
        self._colour_label = QLabel("Not loaded")
        self._colour_label.setStyleSheet("font-weight: 600; color: #334155;")
        swatch_box.addWidget(self._colour_swatch)
        swatch_box.addWidget(self._colour_label, stretch=1)
        swatch_col.addWidget(lbl_colour)
        swatch_col.addLayout(swatch_box)

        colour_row.addLayout(code_col)
        colour_row.addLayout(swatch_col, stretch=1)
        s2.addLayout(colour_row)
        left_layout.addWidget(step2_card)

        # STEP 3: Populated Sticker Lines
        step3_card = QFrame()
        step3_card.setObjectName("Card")
        s3 = QVBoxLayout(step3_card)
        s3.setContentsMargins(16, 14, 16, 14)
        s3.setSpacing(8)

        s3_hdr = QHBoxLayout()
        s3_title = QLabel("3. Retrieved Sticker Lines")
        s3_title.setObjectName("SectionTitle")
        self._line_count_badge = StatusBadge("0 lines populated", "neutral")
        s3_hdr.addWidget(s3_title)
        s3_hdr.addStretch(1)
        s3_hdr.addWidget(self._line_count_badge)
        s3.addLayout(s3_hdr)

        self._lines_container = QVBoxLayout()
        self._lines_container.setSpacing(6)
        self._empty_lines_placeholder = QLabel("Populated lines (Line 1–Line 6) will appear here.")
        self._empty_lines_placeholder.setObjectName("PageSubtitle")
        self._lines_container.addWidget(self._empty_lines_placeholder)
        s3.addLayout(self._lines_container)
        left_layout.addWidget(step3_card)

        # STEP 5 & 6: Quantity & Print Action
        step5_card = QFrame()
        step5_card.setObjectName("Card")
        s5 = QVBoxLayout(step5_card)
        s5.setContentsMargins(16, 14, 16, 14)
        s5.setSpacing(12)

        s5_title = QLabel("4. Print Quantity & Confirm")
        s5_title.setObjectName("SectionTitle")
        s5.addWidget(s5_title)

        qty_row = QHBoxLayout()
        qty_col = QVBoxLayout()
        qty_col.setSpacing(4)
        lbl_qty = QLabel("NUMBER OF STICKERS")
        lbl_qty.setObjectName("FieldLabel")
        self._qty_spin = QSpinBox()
        self._qty_spin.setObjectName("QuantityInput")
        self._qty_spin.setRange(1, 10000)
        self._qty_spin.setValue(self._ctrl.settings.default_quantity)
        self._qty_spin.setToolTip("Positive integer count of stickers to print.")
        qty_col.addWidget(lbl_qty)
        qty_col.addWidget(self._qty_spin)
        qty_row.addLayout(qty_col)

        self._print_btn = QPushButton("PRINT 1 STICKER")
        self._print_btn.setObjectName("PrimaryButton")
        self._print_btn.setMinimumHeight(52)
        self._print_btn.setEnabled(False)
        qty_row.addWidget(self._print_btn, stretch=1)
        s5.addLayout(qty_row)

        self._print_feedback = QLabel("")
        self._print_feedback.setWordWrap(True)
        self._print_feedback.setVisible(False)
        s5.addWidget(self._print_feedback)

        left_layout.addWidget(step5_card)
        left_layout.addStretch(1)

        left_scroll.setWidget(left_container)
        outer.addWidget(left_scroll)

        # RIGHT COLUMN: Live Sticker Preview
        self._preview_widget = StickerPreviewWidget(
            preview_service=self._ctrl.preview_service,
            show_designer_controls=False,
        )
        outer.addWidget(self._preview_widget, stretch=1)

    def _bind_signals(self) -> None:
        self._plan_input.returnPressed.connect(self.perform_lookup)
        self._search_btn.clicked.connect(self.perform_lookup)
        self._clear_btn.clicked.connect(self._on_clear)
        self._qty_spin.valueChanged.connect(self._update_print_button_state)
        self._print_btn.clicked.connect(self._on_print_clicked)

        self._ctrl.product_updated.connect(self._refresh_product_ui)
        self._ctrl.layout_changed.connect(self._refresh_preview_only)
        self._ctrl.colours_changed.connect(self._refresh_product_ui)
        self._ctrl.settings_changed.connect(self._on_settings_changed)

    def focus_plan_input(self) -> None:
        self._plan_input.setFocus()
        self._plan_input.selectAll()

    def load_plan_from_external(self, plan_no: str, quantity: Optional[int] = None) -> None:
        self._plan_input.setText(plan_no)
        if quantity is not None and quantity >= 1:
            self._qty_spin.setValue(quantity)
        self.perform_lookup()

    def _on_settings_changed(self) -> None:
        self._refresh_source_banner()
        self._refresh_preview_only()

    def _refresh_source_banner(self) -> None:
        self._source_badge.set_status(self._ctrl.data_source.source_name, "info")
        p_cfg = self._ctrl.settings.printer
        if p_cfg.printer_name:
            self._printer_status_label.setText(f"Printer: {p_cfg.printer_name}")
        elif p_cfg.simulate_if_no_printer:
            self._printer_status_label.setText("Printer: Simulation Mode (No physical printer)")
        else:
            self._printer_status_label.setText("Printer: Not configured (open Printer Settings)")

    def _on_clear(self) -> None:
        self._plan_input.clear()
        self._print_feedback.setVisible(False)
        self._ctrl.clear_current_product()
        self.focus_plan_input()

    def perform_lookup(self) -> None:
        plan_no = self._plan_input.text().strip()
        self._print_feedback.setVisible(False)
        if not plan_no:
            self._show_lookup_alert("Please enter a Plan No.", "warning")
            self._ctrl.clear_current_product()
            return

        try:
            self._ctrl.lookup_plan(plan_no)
        except SmartLabelError as exc:
            self._ctrl.clear_current_product()
            self._match_badge.set_status("LOOKUP ERROR", "error")
            self._show_lookup_alert(exc.user_message, "error")
        except Exception as exc:
            self._ctrl.clear_current_product()
            self._match_badge.set_status("LOOKUP ERROR", "error")
            self._show_lookup_alert(f"Unexpected error while looking up Plan No.: {exc}", "error")

    def _show_lookup_alert(self, message: str, variant: str) -> None:
        styles = {
            "error": ("#FEE2E2", "#991B1B", "#FCA5A5"),
            "warning": ("#FEF3C7", "#92400E", "#FCD34D"),
            "success": ("#DCFCE7", "#166534", "#86EFAC"),
        }
        bg, fg, border = styles.get(variant, styles["warning"])
        self._lookup_alert.setText(message)
        self._lookup_alert.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
            "border-radius: 7px; padding: 8px 10px; font-size: 12px; font-weight: 600;"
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
        colour = self._ctrl.current_colour
        plan = self._ctrl.current_plan

        self._clear_lines_ui()

        if lookup is None:
            self._match_badge.set_status("Awaiting Plan No.", "neutral")
            self._lookup_alert.setVisible(False)
            self._product_name_field.clear()
            self._sticker_code_field.clear()
            self._colour_swatch.setStyleSheet(
                "background-color: #E2E8F0; border: 1px solid #94A3B8; border-radius: 6px;"
            )
            self._colour_label.setText("Not loaded")
            self._line_count_badge.set_status("0 lines populated", "neutral")
            ph = QLabel("Populated lines (Line 1–Line 6) will appear here.")
            ph.setObjectName("PageSubtitle")
            self._lines_container.addWidget(ph)
            self._preview_widget.set_plan(None)
            self._update_print_button_state()
            return

        if not lookup.found or product is None:
            self._match_badge.set_status("PRODUCT NOT FOUND", "error")
            self._show_lookup_alert(lookup.error_message or "PRODUCT NOT FOUND", "error")
            self._product_name_field.setText("PRODUCT NOT FOUND")
            self._sticker_code_field.clear()
            self._colour_swatch.setStyleSheet(
                "background-color: #FEE2E2; border: 1px solid #FCA5A5; border-radius: 6px;"
            )
            self._colour_label.setText("No product matched")
            self._line_count_badge.set_status("0 lines populated", "neutral")
            ph = QLabel("No sticker lines available.")
            ph.setObjectName("PageSubtitle")
            self._lines_container.addWidget(ph)
            self._preview_widget.set_plan(None)
            self._update_print_button_state()
            return

        # Matched product!
        self._match_badge.set_status(f"MATCHED ({lookup.source_name})", "success")
        self._product_name_field.setText(product.product_name or "(MISSING PRODUCT NAME)")
        self._sticker_code_field.setText(product.sticker_code or "—")

        if colour is not None:
            self._colour_swatch.setStyleSheet(
                f"background-color: {colour.hex_code}; border: 1px solid #64748B; border-radius: 6px;"
            )
            if colour.found:
                self._colour_label.setText(f"{colour.colour_name} ({colour.hex_code})")
                self._colour_label.setStyleSheet("font-weight: 700; color: #0F172A;")
            else:
                self._colour_label.setText(f"UNKNOWN CODE '{colour.sticker_code}'")
                self._colour_label.setStyleSheet("font-weight: 700; color: #DC2626;")

        warnings = list(lookup.warnings)
        if warnings:
            self._show_lookup_alert(" • ".join(warnings), "warning")
        else:
            self._lookup_alert.setVisible(False)

        count = product.populated_count
        self._line_count_badge.set_status(
            f"{count} of 6 lines populated",
            "success" if count > 0 else "error",
        )

        if not product.populated_lines:
            empty_lbl = QLabel("All sticker lines (Line 1–Line 6) are empty.")
            empty_lbl.setStyleSheet("color: #DC2626; font-weight: 600;")
            self._lines_container.addWidget(empty_lbl)
        else:
            for idx, sline in enumerate(product.populated_lines):
                row_frame = QFrame()
                row_frame.setObjectName("SubCard")
                rl = QHBoxLayout(row_frame)
                rl.setContentsMargins(10, 6, 10, 6)
                rl.setSpacing(10)

                tag_txt = f"Line {sline.line_number} • Header" if idx == 0 else f"Line {sline.line_number}"
                tag = StatusBadge(tag_txt, "info" if idx == 0 else "neutral")
                tag.setFixedWidth(105)
                val_lbl = QLabel(sline.text)
                val_lbl.setStyleSheet("font-weight: 600; color: #0F172A; background: transparent;")
                val_lbl.setWordWrap(True)
                rl.addWidget(tag)
                rl.addWidget(val_lbl, stretch=1)
                self._lines_container.addWidget(row_frame)

        self._preview_widget.set_plan(plan)
        self._update_print_button_state()

    def _refresh_preview_only(self) -> None:
        self._preview_widget.set_plan(self._ctrl.current_plan)

    def _update_print_button_state(self) -> None:
        qty = self._qty_spin.value()
        unit = "STICKER" if qty == 1 else "STICKERS"
        self._print_btn.setText(f"PRINT {qty} {unit}")

        product = self._ctrl.current_product
        plan = self._ctrl.current_plan
        can_print = (
            product is not None
            and plan is not None
            and bool(product.product_name.strip())
            and product.populated_count > 0
            and qty >= 1
        )
        self._print_btn.setEnabled(can_print)

    def _on_print_clicked(self) -> None:
        product = self._ctrl.current_product
        plan = self._ctrl.current_plan
        colour = self._ctrl.current_colour
        if product is None or plan is None or colour is None:
            QMessageBox.warning(self, "Cannot Print", "Look up a valid product first.")
            return

        qty = self._qty_spin.value()
        if qty < 1:
            QMessageBox.warning(self, "Invalid Quantity", "Enter a positive number of stickers.")
            return

        if not colour.found:
            reply = QMessageBox.warning(
                self,
                "Unknown Sticker Code",
                f"Sticker Code '{product.sticker_code}' is not mapped in Colour Master.\n\n"
                "Do you still want to proceed with printing?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        if plan.has_overflow:
            reply = QMessageBox.warning(
                self,
                "Text Overflow Warning",
                "Some sticker text overflows the 100 × 60 mm bounds:\n\n"
                + "\n".join(f"• {m}" for m in plan.overflow_messages)
                + "\n\nOpen Sticker Designer to adjust formatting, or print anyway?",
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
                qty=qty,
                status=PrintStatus.FAILED,
                printer_name=p_cfg.printer_name or "(Unconfigured)",
                error_details=exc.user_message,
            )
            QMessageBox.critical(self, "Printer Validation Failed", exc.user_message)
            return

        printer_label = p_cfg.printer_name or "Simulated TSC Printer"
        mode_note = (
            "Pre-coloured label stock (thermal prints text only)"
            if p_cfg.monochrome_mode == MonochromePrintMode.PREPRINTED_HEADER
            else "White thermal stock (Zone A printed as black banner)"
        )

        if p_cfg.confirm_before_print:
            confirm = QMessageBox.question(
                self,
                "Confirm Sticker Print Job",
                f"Plan No.: {product.plan_no}\n"
                f"Product: {product.product_name}\n"
                f"Sticker Code: {product.sticker_code} ({colour.colour_name})\n"
                f"Quantity: {qty} sticker(s)\n"
                f"Printer: {printer_label}\n"
                f"Stock Mode: {mode_note}\n\n"
                "Proceed to print?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                self._record_history(
                    product=product,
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
                qty=qty,
                status=PrintStatus.SUCCESS,
                printer_name=result.printer_name,
                backend_used=result.backend_used,
            )
            self._show_print_feedback(result.message, success=True)
            if self._ctrl.settings.clear_plan_after_print:
                self._on_clear()
        except SmartLabelError as exc:
            self._record_history(
                product=product,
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
        qty: int,
        status: PrintStatus,
        printer_name: str,
        error_details: Optional[str] = None,
        backend_used: Optional[str] = None,
    ) -> None:
        entry = PrintHistoryEntry(
            plan_no=product.plan_no,  # type: ignore[attr-defined]
            product_name=product.product_name,  # type: ignore[attr-defined]
            sticker_code=product.sticker_code,  # type: ignore[attr-defined]
            quantity=qty,
            printed_at=datetime.now(),
            printer_name=printer_name,
            data_source=self._ctrl.data_source.source_name,
            status=status,
            error_details=error_details,
            backend_used=backend_used,
        )
        self._ctrl.history_service.record_job(entry)
        self._ctrl.history_updated.emit()

    def _show_print_feedback(self, message: str, success: bool) -> None:
        if success:
            self._print_feedback.setStyleSheet(
                "background-color: #DCFCE7; color: #166534; border: 1px solid #86EFAC; "
                "border-radius: 7px; padding: 8px 10px; font-weight: 600;"
            )
        else:
            self._print_feedback.setStyleSheet(
                "background-color: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; "
                "border-radius: 7px; padding: 8px 10px; font-weight: 600;"
            )
        self._print_feedback.setText(message)
        self._print_feedback.setVisible(True)
