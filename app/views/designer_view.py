"""Sticker Designer view: manual layout overrides, Auto Fit, Reset, and Lock."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.sticker_preview import StickerPreviewWidget
from models.colour import ColourResolution
from models.layout import LayoutConfig, LineOffset, TextAlignment
from models.product import ProductRecord, StickerLine

_DESIGNER_SAMPLE_3 = ProductRecord(
    plan_no="SAMPLE-3L",
    product_name="Sample 3-Line Product",
    sticker_code="01",
    raw_lines=["PREMIUM COTTON", "SIZE XL", "NAVY BLUE", None, None, None],
    populated_lines=[
        StickerLine(line_number=1, text="PREMIUM COTTON"),
        StickerLine(line_number=2, text="SIZE XL"),
        StickerLine(line_number=3, text="NAVY BLUE"),
    ],
    source_name="Designer Sample",
)

_DESIGNER_SAMPLE_6 = ProductRecord(
    plan_no="SAMPLE-6L",
    product_name="Sample 6-Line Product",
    sticker_code="02",
    raw_lines=["FORMAL SHIRT", "SLIM FIT", "SIZE L", "BLACK", "MRP 1899", "NEW COLLECTION"],
    populated_lines=[
        StickerLine(line_number=1, text="FORMAL SHIRT"),
        StickerLine(line_number=2, text="SLIM FIT"),
        StickerLine(line_number=3, text="SIZE L"),
        StickerLine(line_number=4, text="BLACK"),
        StickerLine(line_number=5, text="MRP 1899"),
        StickerLine(line_number=6, text="NEW COLLECTION"),
    ],
    source_name="Designer Sample",
)


class StickerDesignerView(QWidget):
    """Advanced layout controls with immediate live preview updates."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._updating_ui = False
        self._build_ui()
        self._bind_signals()
        self._sync_controls_from_config()
        self._refresh_preview()

    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(18)

        # LEFT: Controls
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(410)
        scroll.setMaximumWidth(500)

        panel = QWidget()
        panel.setStyleSheet("background: transparent;")
        left = QVBoxLayout(panel)
        left.setContentsMargins(0, 0, 4, 0)
        left.setSpacing(12)

        # Action toolbar card
        act_card = QFrame()
        act_card.setObjectName("Card")
        act_l = QVBoxLayout(act_card)
        act_l.setContentsMargins(14, 12, 14, 12)
        act_l.setSpacing(10)

        hdr_row = QHBoxLayout()
        title = QLabel("Layout Controls")
        title.setObjectName("SectionTitle")
        self._sample_combo = QComboBox()
        self._sample_combo.addItem("Active Product (or 3-Line Sample)", "active_3")
        self._sample_combo.addItem("Preview 6-Line Sample", "sample_6")
        hdr_row.addWidget(title)
        hdr_row.addStretch(1)
        hdr_row.addWidget(self._sample_combo)
        act_l.addLayout(hdr_row)

        btn_row = QHBoxLayout()
        self._auto_fit_btn = QPushButton("Auto Fit")
        self._auto_fit_btn.setObjectName("PrimaryButton")
        self._reset_btn = QPushButton("Reset to Default")
        self._lock_btn = QPushButton("Lock Formatting")
        self._lock_btn.setCheckable(True)
        btn_row.addWidget(self._auto_fit_btn)
        btn_row.addWidget(self._reset_btn)
        btn_row.addWidget(self._lock_btn)
        act_l.addLayout(btn_row)
        left.addWidget(act_card)

        # Zone A & Typography card
        self._controls_card = QFrame()
        self._controls_card.setObjectName("Card")
        cc = QVBoxLayout(self._controls_card)
        cc.setContentsMargins(14, 12, 14, 12)
        cc.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(8)

        self._font_family_combo = QComboBox()
        self._font_family_combo.addItems(["Arial", "Calibri", "Segoe UI", "Tahoma", "Consolas"])

        self._header_height_spin = self._make_dspin(8.0, 28.0, 0.5, " mm")
        self._header_font_h_spin = self._make_dspin(3.0, 20.0, 0.25, " mm")
        self._header_width_pct_spin = self._make_dspin(40.0, 150.0, 5.0, " %")
        self._header_align_combo = self._make_align_combo()

        self._body_font_h_spin = self._make_dspin(2.5, 16.0, 0.25, " mm")
        self._body_width_pct_spin = self._make_dspin(40.0, 150.0, 5.0, " %")
        self._body_align_combo = self._make_align_combo()

        self._line_spacing_spin = self._make_dspin(0.2, 8.0, 0.2, " mm")
        self._char_spacing_spin = self._make_dspin(-0.5, 4.0, 0.1, " mm")

        self._hdr_mx_spin = self._make_dspin(0.5, 15.0, 0.5, " mm")
        self._hdr_my_spin = self._make_dspin(0.5, 10.0, 0.25, " mm")
        self._body_mx_spin = self._make_dspin(0.5, 15.0, 0.5, " mm")
        self._body_mt_spin = self._make_dspin(0.5, 12.0, 0.5, " mm")
        self._body_mb_spin = self._make_dspin(0.5, 12.0, 0.5, " mm")

        form.addRow("Font Family:", self._font_family_combo)
        form.addRow("Zone A Header Height:", self._header_height_spin)
        form.addRow("Header Font Height:", self._header_font_h_spin)
        form.addRow("Header Font Width:", self._header_width_pct_spin)
        form.addRow("Header Alignment:", self._header_align_combo)
        form.addRow("Lower Lines Font Height:", self._body_font_h_spin)
        form.addRow("Lower Lines Font Width:", self._body_width_pct_spin)
        form.addRow("Lower Lines Alignment:", self._body_align_combo)
        form.addRow("Line Spacing:", self._line_spacing_spin)
        form.addRow("Character Spacing:", self._char_spacing_spin)
        form.addRow("Header Margin X:", self._hdr_mx_spin)
        form.addRow("Header Margin Y:", self._hdr_my_spin)
        form.addRow("Body Margin X:", self._body_mx_spin)
        form.addRow("Body Margin Top:", self._body_mt_spin)
        form.addRow("Body Margin Bottom:", self._body_mb_spin)
        cc.addLayout(form)
        left.addWidget(self._controls_card)

        # Individual Line Position Override Card
        self._line_pos_card = QFrame()
        self._line_pos_card.setObjectName("Card")
        lp = QVBoxLayout(self._line_pos_card)
        lp.setContentsMargins(14, 12, 14, 12)
        lp.setSpacing(8)
        lp_title = QLabel("Individual Line Position Offset")
        lp_title.setObjectName("SectionTitle")
        lp.addWidget(lp_title)

        lp_form = QFormLayout()
        self._slot_combo = QComboBox()
        self._slot_combo.addItem("Line 1 (Header Zone A)", 0)
        for i in range(1, 6):
            self._slot_combo.addItem(f"Body Slot {i} (Lower Line {i})", i)
        self._dx_spin = self._make_dspin(-30.0, 30.0, 0.5, " mm")
        self._dy_spin = self._make_dspin(-25.0, 25.0, 0.5, " mm")
        self._clear_line_offset_btn = QPushButton("Reset Selected Line Offset")
        lp_form.addRow("Target Line:", self._slot_combo)
        lp_form.addRow("Horizontal Offset (dX):", self._dx_spin)
        lp_form.addRow("Vertical Offset (dY):", self._dy_spin)
        lp.addLayout(lp_form)
        lp.addWidget(self._clear_line_offset_btn)
        left.addWidget(self._line_pos_card)

        left.addStretch(1)
        scroll.setWidget(panel)
        outer.addWidget(scroll)

        # RIGHT: Live Preview
        self._preview_widget = StickerPreviewWidget(
            preview_service=self._ctrl.preview_service,
            show_designer_controls=True,
        )
        outer.addWidget(self._preview_widget, stretch=1)

    @staticmethod
    def _make_dspin(min_v: float, max_v: float, step: float, suffix: str) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(min_v, max_v)
        sp.setSingleStep(step)
        sp.setSuffix(suffix)
        return sp

    @staticmethod
    def _make_align_combo() -> QComboBox:
        cb = QComboBox()
        cb.addItem("Center", TextAlignment.CENTER.value)
        cb.addItem("Left", TextAlignment.LEFT.value)
        cb.addItem("Right", TextAlignment.RIGHT.value)
        cb.addItem("Justify", TextAlignment.JUSTIFY.value)
        return cb

    def _bind_signals(self) -> None:
        self._sample_combo.currentIndexChanged.connect(self._refresh_preview)
        self._auto_fit_btn.clicked.connect(self._on_auto_fit)
        self._reset_btn.clicked.connect(self._on_reset_default)
        self._lock_btn.toggled.connect(self._on_lock_toggled)

        # Structural controls (always update config)
        for widget in (
            self._font_family_combo,
            self._header_align_combo,
            self._body_align_combo,
        ):
            widget.currentIndexChanged.connect(self._on_structural_changed)

        for spin in (
            self._header_height_spin,
            self._line_spacing_spin,
            self._char_spacing_spin,
            self._hdr_mx_spin,
            self._hdr_my_spin,
            self._body_mx_spin,
            self._body_mt_spin,
            self._body_mb_spin,
        ):
            spin.valueChanged.connect(self._on_structural_changed)

        # Manual font overrides (activate manual_override_active)
        for spin in (
            self._header_font_h_spin,
            self._header_width_pct_spin,
            self._body_font_h_spin,
            self._body_width_pct_spin,
        ):
            spin.valueChanged.connect(self._on_manual_font_changed)

        self._slot_combo.currentIndexChanged.connect(self._load_selected_line_offset)
        self._dx_spin.valueChanged.connect(self._on_line_offset_changed)
        self._dy_spin.valueChanged.connect(self._on_line_offset_changed)
        self._clear_line_offset_btn.clicked.connect(self._on_clear_line_offset)

        self._ctrl.product_updated.connect(self._refresh_preview)
        self._ctrl.colours_changed.connect(self._refresh_preview)
        self._ctrl.layout_changed.connect(self._on_external_layout_changed)

    def _on_external_layout_changed(self) -> None:
        self._sync_controls_from_config()
        self._refresh_preview()

    def _sync_controls_from_config(self) -> None:
        cfg = self._ctrl.settings.layout
        self._updating_ui = True
        try:
            idx = self._font_family_combo.findText(cfg.font_family)
            if idx >= 0:
                self._font_family_combo.setCurrentIndex(idx)
            self._header_height_spin.setValue(cfg.header_height_mm)
            self._header_font_h_spin.setValue(cfg.manual_header_font_mm or 8.0)
            self._header_width_pct_spin.setValue((cfg.manual_header_width_scale or 1.0) * 100.0)
            self._header_align_combo.setCurrentIndex(
                max(0, self._header_align_combo.findData(cfg.header_alignment.value))
            )
            self._body_font_h_spin.setValue(cfg.manual_body_font_mm or 6.0)
            self._body_width_pct_spin.setValue((cfg.manual_body_width_scale or 1.0) * 100.0)
            self._body_align_combo.setCurrentIndex(
                max(0, self._body_align_combo.findData(cfg.body_alignment.value))
            )
            self._line_spacing_spin.setValue(cfg.line_spacing_mm)
            self._char_spacing_spin.setValue(cfg.char_spacing_mm)
            self._hdr_mx_spin.setValue(cfg.header_margin_x_mm)
            self._hdr_my_spin.setValue(cfg.header_margin_y_mm)
            self._body_mx_spin.setValue(cfg.body_margin_x_mm)
            self._body_mt_spin.setValue(cfg.body_margin_top_mm)
            self._body_mb_spin.setValue(cfg.body_margin_bottom_mm)

            self._lock_btn.setChecked(cfg.is_locked)
            self._lock_btn.setText("Unlock Formatting" if cfg.is_locked else "Lock Formatting")
            self._apply_lock_state(cfg.is_locked)
            self._load_selected_line_offset()
        finally:
            self._updating_ui = False

    def _apply_lock_state(self, locked: bool) -> None:
        self._controls_card.setEnabled(not locked)
        self._line_pos_card.setEnabled(not locked)
        self._auto_fit_btn.setEnabled(not locked)
        self._reset_btn.setEnabled(not locked)

    def _load_selected_line_offset(self) -> None:
        slot = int(self._slot_combo.currentData() or 0)
        offset = self._ctrl.settings.layout.line_offsets.get(slot, LineOffset(slot_index=slot))
        was = self._updating_ui
        self._updating_ui = True
        self._dx_spin.setValue(offset.dx_mm)
        self._dy_spin.setValue(offset.dy_mm)
        self._updating_ui = was

    def _on_structural_changed(self) -> None:
        if self._updating_ui:
            return
        cfg = self._ctrl.settings.layout.model_copy(deep=True)
        cfg.font_family = self._font_family_combo.currentText()
        cfg.header_height_mm = float(self._header_height_spin.value())
        cfg.header_alignment = TextAlignment(self._header_align_combo.currentData())
        cfg.body_alignment = TextAlignment(self._body_align_combo.currentData())
        cfg.line_spacing_mm = float(self._line_spacing_spin.value())
        cfg.char_spacing_mm = float(self._char_spacing_spin.value())
        cfg.header_margin_x_mm = float(self._hdr_mx_spin.value())
        cfg.header_margin_y_mm = float(self._hdr_my_spin.value())
        cfg.body_margin_x_mm = float(self._body_mx_spin.value())
        cfg.body_margin_top_mm = float(self._body_mt_spin.value())
        cfg.body_margin_bottom_mm = float(self._body_mb_spin.value())
        self._ctrl.update_layout_config(cfg)

    def _on_manual_font_changed(self) -> None:
        if self._updating_ui:
            return
        cfg = self._ctrl.settings.layout.model_copy(deep=True)
        cfg.manual_override_active = True
        cfg.manual_header_font_mm = float(self._header_font_h_spin.value())
        cfg.manual_header_width_scale = float(self._header_width_pct_spin.value()) / 100.0
        cfg.manual_body_font_mm = float(self._body_font_h_spin.value())
        cfg.manual_body_width_scale = float(self._body_width_pct_spin.value()) / 100.0
        self._ctrl.update_layout_config(cfg)

    def _on_line_offset_changed(self) -> None:
        if self._updating_ui:
            return
        slot = int(self._slot_combo.currentData() or 0)
        cfg = self._ctrl.settings.layout.model_copy(deep=True)
        cfg.line_offsets[slot] = LineOffset(
            slot_index=slot,
            dx_mm=float(self._dx_spin.value()),
            dy_mm=float(self._dy_spin.value()),
        )
        self._ctrl.update_layout_config(cfg)

    def _on_clear_line_offset(self) -> None:
        slot = int(self._slot_combo.currentData() or 0)
        cfg = self._ctrl.settings.layout.model_copy(deep=True)
        cfg.line_offsets.pop(slot, None)
        self._ctrl.update_layout_config(cfg)
        self._load_selected_line_offset()

    def _on_auto_fit(self) -> None:
        cfg = self._ctrl.settings.layout.model_copy(deep=True)
        cfg.manual_override_active = False
        cfg.manual_header_font_mm = None
        cfg.manual_header_width_scale = None
        cfg.manual_body_font_mm = None
        cfg.manual_body_width_scale = None
        cfg.line_offsets.clear()
        self._ctrl.update_layout_config(cfg)
        self._sync_controls_from_config()

    def _on_reset_default(self) -> None:
        self._ctrl.update_layout_config(LayoutConfig())
        self._sync_controls_from_config()

    def _on_lock_toggled(self, checked: bool) -> None:
        if self._updating_ui:
            return
        cfg = self._ctrl.settings.layout.model_copy(deep=True)
        cfg.is_locked = checked
        self._ctrl.update_layout_config(cfg)
        self._lock_btn.setText("Unlock Formatting" if checked else "Lock Formatting")
        self._apply_lock_state(checked)

    def _refresh_preview(self) -> None:
        mode = self._sample_combo.currentData()
        if mode == "sample_6":
            product = _DESIGNER_SAMPLE_6
            colour = self._ctrl.colour_service.resolve_colour(product.sticker_code)
            plan = self._ctrl.layout_service.compute_layout(
                product, colour, self._ctrl.settings.layout
            )
        elif self._ctrl.current_plan is not None:
            plan = self._ctrl.current_plan
        else:
            product = _DESIGNER_SAMPLE_3
            colour = self._ctrl.colour_service.resolve_colour(product.sticker_code)
            plan = self._ctrl.layout_service.compute_layout(
                product, colour, self._ctrl.settings.layout
            )

        # Reflect auto-calculated font sizes in spinboxes when Auto-Fit is active
        if not self._ctrl.settings.layout.manual_override_active:
            self._updating_ui = True
            try:
                hdr = next((l for l in plan.lines if l.zone == "header"), None)
                body = [l for l in plan.lines if l.zone == "body"]
                if hdr:
                    self._header_font_h_spin.setValue(hdr.font_height_mm)
                    self._header_width_pct_spin.setValue(hdr.font_width_scale * 100.0)
                if body:
                    self._body_font_h_spin.setValue(body[0].font_height_mm)
                    self._body_width_pct_spin.setValue(body[0].font_width_scale * 100.0)
            finally:
                self._updating_ui = False

        self._preview_widget.set_plan(plan)
