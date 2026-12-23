"""Three-zone Sticker Designer view with Header, Body, Barcode, and General tabs."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from app.widgets.sticker_preview import StickerPreviewWidget
from models.exceptions import SmartLabelError
from models.layout import (
    BarcodeFormat,
    BarcodePosition,
    BarcodeRotation,
    LayoutConfig,
    LineOffset,
    MissingBarcodePolicy,
    TextAlignment,
    VerticalAlignment,
    default_rotation_for_format,
)
from models.product import ProductRecord, StickerLine

_SAMPLE_3 = ProductRecord(
    item_no="01291",
    product_name="Cotton Shirt (3-Line Sample)",
    barcode_no="8901234501290",
    barcode_from_master=True,
    barcode_status="valid",
    raw_lines=["OXFORD FORMAL", "SIZE: 40 (L) - SLIM FIT", "SKY BLUE - 100% COTTON", None, None, None],
    populated_lines=[
        StickerLine(line_number=1, text="OXFORD FORMAL"),
        StickerLine(line_number=2, text="SIZE: 40 (L) - SLIM FIT"),
        StickerLine(line_number=3, text="SKY BLUE - 100% COTTON"),
    ],
    source_name="Designer Sample",
)

_SAMPLE_6 = ProductRecord(
    item_no="01450",
    product_name="Denim Jeans (6-Line Sample)",
    barcode_no="8901234501450",
    barcode_from_master=True,
    barcode_status="valid",
    raw_lines=["DENIM JEANS", "SIZE 32 - SLIM TAPER", "INDIGO BLUE", "MRP 2,199 (INCL. TAXES)", "CORE COLLECTION", "STONE WASHED"],
    populated_lines=[
        StickerLine(line_number=1, text="DENIM JEANS"),
        StickerLine(line_number=2, text="SIZE 32 - SLIM TAPER"),
        StickerLine(line_number=3, text="INDIGO BLUE"),
        StickerLine(line_number=4, text="MRP 2,199 (INCL. TAXES)"),
        StickerLine(line_number=5, text="CORE COLLECTION"),
        StickerLine(line_number=6, text="STONE WASHED"),
    ],
    source_name="Designer Sample",
)

_SAMPLE_NO_BC = ProductRecord(
    item_no="09999",
    product_name="No-Barcode Sample",
    barcode_no="",
    barcode_status="missing",
    raw_lines=["CLASSIC COTTON", "SIZE: M (38)", "NAVY BLUE", "MRP 1,499", None, None],
    populated_lines=[
        StickerLine(line_number=1, text="CLASSIC COTTON"),
        StickerLine(line_number=2, text="SIZE: M (38)"),
        StickerLine(line_number=3, text="NAVY BLUE"),
        StickerLine(line_number=4, text="MRP 1,499"),
    ],
    source_name="Designer Sample",
)


class StickerDesignerView(QWidget):
    """Three-zone layout editor with draft state, unsaved warnings, and live preview."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._draft: LayoutConfig = controller.settings.layout.model_copy(deep=True)
        self._dirty: bool = False
        self._updating_ui: bool = False
        self._build_ui()
        self._bind_signals()
        self._sync_ui_from_draft()
        self._refresh_preview()

    @property
    def is_dirty(self) -> bool:
        return self._dirty

    def confirm_discard_if_dirty(self) -> bool:
        if not self._dirty:
            return True
        reply = QMessageBox.warning(
            self,
            "Unsaved Layout Changes",
            "You have unsaved changes in Sticker Designer.\n\nDiscard unsaved changes and leave?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Discard:
            self._on_cancel()
            return True
        return False

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 16)
        root.setSpacing(12)

        # Top action bar
        top_bar = QFrame()
        top_bar.setObjectName("Card")
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(14, 10, 14, 10)
        tb.setSpacing(8)

        sample_lbl = QLabel("SAMPLE:")
        sample_lbl.setObjectName("FieldLabel")
        tb.addWidget(sample_lbl)
        self._sample_combo = QComboBox()
        self._sample_combo.setMinimumWidth(240)
        self._sample_combo.addItem("Active Product (or 3-Line Sample)", "active_3")
        self._sample_combo.addItem("6-Line Full Sample", "sample_6")
        self._sample_combo.addItem("No-Barcode Full-Width Sample", "sample_no_bc")
        tb.addWidget(self._sample_combo)

        self._dirty_badge = StatusBadge("Saved", "success")
        tb.addWidget(self._dirty_badge)
        tb.addStretch(1)

        self._auto_fit_btn = QPushButton("Auto Fit")
        self._reset_btn = QPushButton("Reset to Default")
        self._cancel_btn = QPushButton("Cancel")
        self._save_btn = QPushButton("Save Changes")
        self._save_btn.setObjectName("PrimaryButton")
        tb.addWidget(self._auto_fit_btn)
        tb.addWidget(self._reset_btn)
        tb.addWidget(self._cancel_btn)
        tb.addWidget(self._save_btn)
        root.addWidget(top_bar)

        # Main two-column split: Tabs left, Live Preview right
        split = QHBoxLayout()
        split.setSpacing(16)

        self._tabs = QTabWidget()
        self._tabs.setMinimumWidth(435)
        self._tabs.setMaximumWidth(520)

        self._tabs.addTab(self._build_header_tab(), "Header Zone")
        self._tabs.addTab(self._build_body_tab(), "Body Zone")
        self._tabs.addTab(self._build_barcode_tab(), "Barcode Zone")
        self._tabs.addTab(self._build_general_tab(), "General")
        split.addWidget(self._tabs)

        self._preview_widget = StickerPreviewWidget(
            preview_service=self._ctrl.preview_service,
            show_designer_controls=True,
            default_show_guides=True,
        )
        split.addWidget(self._preview_widget, stretch=1)
        root.addLayout(split, stretch=1)

    def _wrap_scroll(self, form: QFormLayout) -> QScrollArea:
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        w.setObjectName("TransparentContainer")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.addLayout(form)
        layout.addStretch(1)
        scroll.setWidget(w)
        return scroll

    @staticmethod
    def _dspin(min_v: float, max_v: float, step: float, suffix: str) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(min_v, max_v)
        sp.setSingleStep(step)
        sp.setSuffix(suffix)
        return sp

    @staticmethod
    def _halign_combo() -> QComboBox:
        cb = QComboBox()
        cb.addItem("Center", TextAlignment.CENTER.value)
        cb.addItem("Left", TextAlignment.LEFT.value)
        cb.addItem("Right", TextAlignment.RIGHT.value)
        cb.addItem("Justify", TextAlignment.JUSTIFY.value)
        return cb

    @staticmethod
    def _valign_combo() -> QComboBox:
        cb = QComboBox()
        cb.addItem("Middle", VerticalAlignment.CENTER.value)
        cb.addItem("Top", VerticalAlignment.TOP.value)
        cb.addItem("Bottom", VerticalAlignment.BOTTOM.value)
        return cb

    @staticmethod
    def _font_combo() -> QComboBox:
        cb = QComboBox()
        cb.addItems(["Arial", "Calibri", "Segoe UI", "Tahoma", "Verdana", "Consolas"])
        return cb

    def _build_header_tab(self) -> QScrollArea:
        f = QFormLayout()
        f.setSpacing(10)
        self._hdr_height = self._dspin(8.0, 28.0, 0.5, " mm")
        self._hdr_font = self._font_combo()
        self._hdr_auto_fit = QCheckBox("Auto Fit Header Line 1")
        self._hdr_bold = QCheckBox("Bold Header Text")
        self._hdr_font_size = self._dspin(3.0, 22.0, 0.25, " mm")
        self._hdr_width_pct = self._dspin(40.0, 150.0, 5.0, " %")
        self._hdr_halign = self._halign_combo()
        self._hdr_valign = self._valign_combo()
        self._hdr_mx = self._dspin(0.5, 15.0, 0.5, " mm")
        self._hdr_my = self._dspin(0.5, 10.0, 0.25, " mm")

        f.addRow("Zone 1 Height (Fixed):", self._hdr_height)
        f.addRow("Font Family:", self._hdr_font)
        f.addRow("", self._hdr_auto_fit)
        f.addRow("", self._hdr_bold)
        f.addRow("Manual Font Size:", self._hdr_font_size)
        f.addRow("Manual Width Scale:", self._hdr_width_pct)
        f.addRow("Horizontal Alignment:", self._hdr_halign)
        f.addRow("Vertical Alignment:", self._hdr_valign)
        f.addRow("Horizontal Margin:", self._hdr_mx)
        f.addRow("Vertical Margin:", self._hdr_my)
        note = QLabel("Zone 1 always uses white background with black text and displays Line 1 only.")
        note.setObjectName("PageSubtitle")
        note.setWordWrap(True)
        f.addRow(note)
        return self._wrap_scroll(f)

    def _build_body_tab(self) -> QScrollArea:
        f = QFormLayout()
        f.setSpacing(10)
        self._body_font = self._font_combo()
        self._body_auto_fit = QCheckBox("Auto Fit Body Lines 2–6")
        self._body_bold = QCheckBox("Bold Body Text")
        self._body_font_size = self._dspin(2.5, 18.0, 0.25, " mm")
        self._body_width_pct = self._dspin(40.0, 150.0, 5.0, " %")
        self._body_min_font = self._dspin(2.0, 10.0, 0.25, " mm")
        self._body_max_font = self._dspin(3.0, 18.0, 0.25, " mm")
        self._body_line_spacing = self._dspin(0.2, 8.0, 0.2, " mm")
        self._body_char_spacing = self._dspin(-0.5, 4.0, 0.1, " mm")
        self._body_halign = self._halign_combo()
        self._body_valign = self._valign_combo()
        self._body_mx = self._dspin(0.5, 15.0, 0.5, " mm")
        self._body_mt = self._dspin(0.5, 12.0, 0.5, " mm")
        self._body_mb = self._dspin(0.5, 12.0, 0.5, " mm")

        self._slot_combo = QComboBox()
        self._slot_combo.addItem("Line 1 (Header Zone)", 0)
        for i in range(1, 6):
            self._slot_combo.addItem(f"Body Slot {i} (Lines 2–6)", i)
        self._dx_spin = self._dspin(-30.0, 30.0, 0.5, " mm")
        self._dy_spin = self._dspin(-25.0, 25.0, 0.5, " mm")

        f.addRow("Font Family:", self._body_font)
        f.addRow("", self._body_auto_fit)
        f.addRow("", self._body_bold)
        f.addRow("Manual Font Size:", self._body_font_size)
        f.addRow("Manual Width Scale:", self._body_width_pct)
        f.addRow("Min Auto Font Size:", self._body_min_font)
        f.addRow("Max Auto Font Size:", self._body_max_font)
        f.addRow("Line Spacing:", self._body_line_spacing)
        f.addRow("Character Spacing:", self._body_char_spacing)
        f.addRow("Horizontal Alignment:", self._body_halign)
        f.addRow("Vertical Alignment:", self._body_valign)
        f.addRow("Side Margin:", self._body_mx)
        f.addRow("Top Margin:", self._body_mt)
        f.addRow("Bottom Margin:", self._body_mb)
        f.addRow("Line Offset Target:", self._slot_combo)
        f.addRow("Offset X (dX):", self._dx_spin)
        f.addRow("Offset Y (dY):", self._dy_spin)
        return self._wrap_scroll(f)

    def _build_barcode_tab(self) -> QScrollArea:
        f = QFormLayout()
        f.setSpacing(10)
        self._bc_enabled = QCheckBox("Enable Zone 3 Barcode Printing")
        self._bc_format = QComboBox()
        self._bc_format.addItem("Code 128 Barcode", BarcodeFormat.CODE128.value)
        self._bc_format.addItem("Code 39 Barcode", BarcodeFormat.CODE39.value)
        self._bc_format.addItem("UPC-A (12 digits + check digit)", BarcodeFormat.UPCA.value)
        self._bc_format.addItem("QR Code", BarcodeFormat.QR.value)

        self._bc_rotation = QComboBox()
        self._bc_rotation.addItem("90° Anticlockwise (Default for linear)", BarcodeRotation.DEG_90_CCW.value)
        self._bc_rotation.addItem("0° (Default for QR / Horizontal)", BarcodeRotation.DEG_0.value)
        self._bc_rotation.addItem("180° (Inverted)", BarcodeRotation.DEG_180.value)
        self._bc_rotation.addItem("90° Clockwise", BarcodeRotation.DEG_90_CW.value)

        self._bc_pos = QComboBox()
        self._bc_pos.addItem("Right Side (Default)", BarcodePosition.RIGHT.value)
        self._bc_pos.addItem("Left Side", BarcodePosition.LEFT.value)

        self._bc_zone_w = self._dspin(8.0, 45.0, 0.5, " mm")
        self._bc_gap = self._dspin(0.5, 12.0, 0.5, " mm")
        self._bc_quiet = self._dspin(1.0, 10.0, 0.5, " mm")
        self._bc_mod_w = self._dspin(0.20, 1.50, 0.05, " mm")
        self._bc_hri = QCheckBox("Show Human-Readable Barcode Text")
        self._bc_policy = QComboBox()
        self._bc_policy.addItem("Warn & Print Without Barcode", MissingBarcodePolicy.WARN_AND_PRINT_WITHOUT.value)
        self._bc_policy.addItem("Block Printing If Missing/Invalid", MissingBarcodePolicy.BLOCK_PRINT.value)

        source_lbl = QLabel("Barcode No. column in Product Master")
        source_lbl.setObjectName("AccentText")

        f.addRow("", self._bc_enabled)
        f.addRow("Data Source:", source_lbl)
        f.addRow("Format:", self._bc_format)
        f.addRow("Rotation:", self._bc_rotation)
        f.addRow("Position:", self._bc_pos)
        f.addRow("Zone 3 Width:", self._bc_zone_w)
        f.addRow("Gap from Zone 2:", self._bc_gap)
        f.addRow("Quiet Zone:", self._bc_quiet)
        f.addRow("Module Width:", self._bc_mod_w)
        f.addRow("", self._bc_hri)
        f.addRow("Missing Barcode Policy:", self._bc_policy)
        return self._wrap_scroll(f)

    def _build_general_tab(self) -> QScrollArea:
        f = QFormLayout()
        f.setSpacing(10)
        self._gen_w = self._dspin(40.0, 200.0, 1.0, " mm")
        self._gen_h = self._dspin(25.0, 200.0, 1.0, " mm")
        self._gen_preview_scale = self._dspin(0.5, 2.0, 0.1, "×")
        self._gen_excel_fmt = QCheckBox("Use Excel Cell Formatting (Alignment, Italic, Underline)")
        self._gen_lock = QCheckBox("Lock Formatting Against Accidental Edits")
        f.addRow("Sticker Width:", self._gen_w)
        f.addRow("Sticker Height:", self._gen_h)
        f.addRow("Preview Scaling:", self._gen_preview_scale)
        f.addRow("", self._gen_excel_fmt)
        f.addRow("", self._gen_lock)
        note = QLabel("Print offsets (X/Y) are configured in Printer Settings. Both Preview and printing share one exact rendering engine.")
        note.setObjectName("PageSubtitle")
        note.setWordWrap(True)
        f.addRow(note)
        return self._wrap_scroll(f)

    def _bind_signals(self) -> None:
        self._sample_combo.currentIndexChanged.connect(self._refresh_preview)
        self._auto_fit_btn.clicked.connect(self._on_auto_fit)
        self._reset_btn.clicked.connect(self._on_reset_default)
        self._cancel_btn.clicked.connect(self._on_cancel)
        self._save_btn.clicked.connect(self._on_save)

        for w in (
            self._hdr_height, self._hdr_mx, self._hdr_my,
            self._body_min_font, self._body_max_font,
            self._body_line_spacing, self._body_char_spacing,
            self._body_mx, self._body_mt, self._body_mb,
            self._bc_zone_w, self._bc_gap, self._bc_quiet, self._bc_mod_w,
            self._gen_w, self._gen_h, self._gen_preview_scale,
        ):
            w.valueChanged.connect(self._on_draft_changed)

        for w in (self._hdr_font_size, self._hdr_width_pct, self._body_font_size, self._body_width_pct):
            w.valueChanged.connect(self._on_manual_font_changed)

        for cb in (
            self._hdr_font, self._hdr_halign, self._hdr_valign,
            self._body_font, self._body_halign, self._body_valign,
            self._bc_rotation, self._bc_pos, self._bc_policy,
        ):
            cb.currentIndexChanged.connect(self._on_draft_changed)
        self._bc_format.currentIndexChanged.connect(self._on_barcode_format_changed)

        for chk in (
            self._hdr_auto_fit, self._hdr_bold,
            self._body_auto_fit, self._body_bold,
            self._bc_enabled, self._bc_hri, self._gen_excel_fmt, self._gen_lock,
        ):
            chk.toggled.connect(self._on_draft_changed)

        self._slot_combo.currentIndexChanged.connect(self._load_line_offset)
        self._dx_spin.valueChanged.connect(self._on_line_offset_changed)
        self._dy_spin.valueChanged.connect(self._on_line_offset_changed)

        self._ctrl.settings_changed.connect(self._on_external_settings_changed)
        self._ctrl.product_updated.connect(self._refresh_preview)

    def refresh_theme_styles(self) -> None:
        self._dirty_badge.refresh_theme()
        self._preview_widget.refresh_theme_styles()

    def _on_barcode_format_changed(self) -> None:
        if self._updating_ui:
            return
        fmt = BarcodeFormat(self._bc_format.currentData())
        default_rot = default_rotation_for_format(fmt)
        idx = self._bc_rotation.findData(default_rot.value)
        if idx >= 0:
            self._updating_ui = True
            self._bc_rotation.setCurrentIndex(idx)
            self._updating_ui = False
        self._on_draft_changed()

    def _on_external_settings_changed(self) -> None:
        if not self._dirty:
            self._draft = self._ctrl.settings.layout.model_copy(deep=True)
            self._sync_ui_from_draft()
            self._refresh_preview()

    def _sync_ui_from_draft(self) -> None:
        d = self._draft
        self._updating_ui = True
        try:
            self._hdr_height.setValue(d.header_height_mm)
            self._hdr_font.setCurrentText(d.header_font_family)
            self._hdr_auto_fit.setChecked(d.header_auto_fit)
            self._hdr_bold.setChecked(d.header_bold)
            self._hdr_font_size.setValue(d.manual_header_font_mm or 8.0)
            self._hdr_width_pct.setValue((d.manual_header_width_scale or 1.0) * 100.0)
            self._hdr_halign.setCurrentIndex(max(0, self._hdr_halign.findData(d.header_alignment.value)))
            self._hdr_valign.setCurrentIndex(max(0, self._hdr_valign.findData(d.header_vertical_alignment.value)))
            self._hdr_mx.setValue(d.header_margin_x_mm)
            self._hdr_my.setValue(d.header_margin_y_mm)

            self._body_font.setCurrentText(d.body_font_family)
            self._body_auto_fit.setChecked(d.body_auto_fit)
            self._body_bold.setChecked(d.body_bold)
            self._body_font_size.setValue(d.manual_body_font_mm or 6.0)
            self._body_width_pct.setValue((d.manual_body_width_scale or 1.0) * 100.0)
            self._body_min_font.setValue(d.min_body_font_mm)
            self._body_max_font.setValue(d.max_body_font_mm)
            self._body_line_spacing.setValue(d.line_spacing_mm)
            self._body_char_spacing.setValue(d.char_spacing_mm)
            self._body_halign.setCurrentIndex(max(0, self._body_halign.findData(d.body_alignment.value)))
            self._body_valign.setCurrentIndex(max(0, self._body_valign.findData(d.body_vertical_alignment.value)))
            self._body_mx.setValue(d.body_margin_x_mm)
            self._body_mt.setValue(d.body_margin_top_mm)
            self._body_mb.setValue(d.body_margin_bottom_mm)

            bc = d.barcode
            self._bc_enabled.setChecked(bc.enabled)
            if self._bc_format.findData(bc.format.value) < 0 and bc.format == BarcodeFormat.EAN13:
                self._bc_format.addItem("EAN-13 (Legacy)", BarcodeFormat.EAN13.value)
            self._bc_format.setCurrentIndex(max(0, self._bc_format.findData(bc.format.value)))
            self._bc_rotation.setCurrentIndex(max(0, self._bc_rotation.findData(bc.rotation.value)))
            self._bc_pos.setCurrentIndex(max(0, self._bc_pos.findData(bc.position.value)))
            self._bc_zone_w.setValue(bc.zone_width_mm)
            self._bc_gap.setValue(bc.gap_from_body_mm)
            self._bc_quiet.setValue(bc.quiet_zone_mm)
            self._bc_mod_w.setValue(bc.module_width_mm)
            self._bc_hri.setChecked(bc.show_human_readable)
            self._bc_policy.setCurrentIndex(max(0, self._bc_policy.findData(bc.missing_policy.value)))

            self._gen_w.setValue(d.sticker_width_mm)
            self._gen_h.setValue(d.sticker_height_mm)
            self._gen_preview_scale.setValue(d.preview_scale)
            self._gen_excel_fmt.setChecked(d.use_excel_formatting)
            self._gen_lock.setChecked(d.is_locked)
            self._load_line_offset()
        finally:
            self._updating_ui = False

    def _load_line_offset(self) -> None:
        slot = int(self._slot_combo.currentData() or 0)
        off = self._draft.line_offsets.get(slot, LineOffset(slot_index=slot))
        was = self._updating_ui
        self._updating_ui = True
        self._dx_spin.setValue(off.dx_mm)
        self._dy_spin.setValue(off.dy_mm)
        self._updating_ui = was

    def _mark_dirty(self, dirty: bool) -> None:
        self._dirty = dirty
        if dirty:
            self._dirty_badge.set_status("Unsaved Changes", "warning")
        else:
            self._dirty_badge.set_status("Saved", "success")

    def _on_draft_changed(self) -> None:
        if self._updating_ui:
            return
        d = self._draft
        d.header_height_mm = float(self._hdr_height.value())
        d.header_font_family = self._hdr_font.currentText()
        d.header_auto_fit = self._hdr_auto_fit.isChecked()
        d.body_auto_fit = self._body_auto_fit.isChecked()
        if d.header_auto_fit and d.body_auto_fit:
            d.manual_override_active = False
        d.header_bold = self._hdr_bold.isChecked()
        d.header_alignment = TextAlignment(self._hdr_halign.currentData())
        d.header_vertical_alignment = VerticalAlignment(self._hdr_valign.currentData())
        d.header_margin_x_mm = float(self._hdr_mx.value())
        d.header_margin_y_mm = float(self._hdr_my.value())

        d.body_font_family = self._body_font.currentText()
        d.body_auto_fit = self._body_auto_fit.isChecked()
        d.body_bold = self._body_bold.isChecked()
        d.min_body_font_mm = float(self._body_min_font.value())
        d.max_body_font_mm = max(d.min_body_font_mm + 0.5, float(self._body_max_font.value()))
        d.line_spacing_mm = float(self._body_line_spacing.value())
        d.char_spacing_mm = float(self._body_char_spacing.value())
        d.body_alignment = TextAlignment(self._body_halign.currentData())
        d.body_vertical_alignment = VerticalAlignment(self._body_valign.currentData())
        d.body_margin_x_mm = float(self._body_mx.value())
        d.body_margin_top_mm = float(self._body_mt.value())
        d.body_margin_bottom_mm = float(self._body_mb.value())

        d.barcode.enabled = self._bc_enabled.isChecked()
        d.barcode.format = BarcodeFormat(self._bc_format.currentData())
        d.barcode.rotation = BarcodeRotation(int(self._bc_rotation.currentData()))
        d.barcode.position = BarcodePosition(self._bc_pos.currentData())
        d.barcode.zone_width_mm = float(self._bc_zone_w.value())
        d.barcode.gap_from_body_mm = float(self._bc_gap.value())
        d.barcode.quiet_zone_mm = float(self._bc_quiet.value())
        d.barcode.module_width_mm = float(self._bc_mod_w.value())
        d.barcode.show_human_readable = self._bc_hri.isChecked()
        d.barcode.missing_policy = MissingBarcodePolicy(self._bc_policy.currentData())

        d.sticker_width_mm = float(self._gen_w.value())
        d.sticker_height_mm = float(self._gen_h.value())
        d.preview_scale = float(self._gen_preview_scale.value())
        d.use_excel_formatting = self._gen_excel_fmt.isChecked()
        d.is_locked = self._gen_lock.isChecked()
        self._mark_dirty(True)
        self._refresh_preview()

    def _on_manual_font_changed(self) -> None:
        if self._updating_ui:
            return
        d = self._draft
        d.manual_override_active = True
        d.header_auto_fit = False
        d.body_auto_fit = False
        d.manual_header_font_mm = float(self._hdr_font_size.value())
        d.manual_header_width_scale = float(self._hdr_width_pct.value()) / 100.0
        d.manual_body_font_mm = float(self._body_font_size.value())
        d.manual_body_width_scale = float(self._body_width_pct.value()) / 100.0
        was = self._updating_ui
        self._updating_ui = True
        self._hdr_auto_fit.setChecked(False)
        self._body_auto_fit.setChecked(False)
        self._updating_ui = was
        self._mark_dirty(True)
        self._refresh_preview()

    def _on_line_offset_changed(self) -> None:
        if self._updating_ui:
            return
        slot = int(self._slot_combo.currentData() or 0)
        self._draft.line_offsets[slot] = LineOffset(
            slot_index=slot,
            dx_mm=float(self._dx_spin.value()),
            dy_mm=float(self._dy_spin.value()),
        )
        self._mark_dirty(True)
        self._refresh_preview()

    def _on_auto_fit(self) -> None:
        d = self._draft
        d.manual_override_active = False
        d.header_auto_fit = True
        d.body_auto_fit = True
        d.manual_header_font_mm = None
        d.manual_header_width_scale = None
        d.manual_body_font_mm = None
        d.manual_body_width_scale = None
        d.line_offsets.clear()
        self._sync_ui_from_draft()
        self._mark_dirty(True)
        self._refresh_preview()

    def _on_reset_default(self) -> None:
        self._draft = LayoutConfig()
        self._sync_ui_from_draft()
        self._mark_dirty(True)
        self._refresh_preview()

    def _on_cancel(self) -> None:
        self._draft = self._ctrl.settings.layout.model_copy(deep=True)
        self._sync_ui_from_draft()
        self._mark_dirty(False)
        self._refresh_preview()

    def _on_save(self) -> None:
        try:
            self._ctrl.update_layout_config(
                self._draft.model_copy(deep=True),
                persist=True,
                action="Sticker Layout Saved",
            )
            self._mark_dirty(False)
            QMessageBox.information(self, "Sticker Designer", "Layout settings saved and applied.")
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Save Failed", exc.user_message)

    def _refresh_preview(self) -> None:
        mode = self._sample_combo.currentData()
        if mode == "sample_6":
            product = _SAMPLE_6
        elif mode == "sample_no_bc":
            product = _SAMPLE_NO_BC
        elif self._ctrl.current_product is not None:
            product = self._ctrl.current_product
        else:
            product = _SAMPLE_3

        plan = self._ctrl.layout_service.compute_layout(product, self._draft)
        self._preview_widget.set_plan(plan, barcode_config=self._draft.barcode)
