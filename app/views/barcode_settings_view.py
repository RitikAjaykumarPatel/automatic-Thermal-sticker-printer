"""Dedicated Administrator Barcode Settings & Validation view."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from models.exceptions import SmartLabelError
from models.layout import (
    BarcodeConfig,
    BarcodeFormat,
    BarcodePosition,
    BarcodeRotation,
    MissingBarcodePolicy,
)
from services.barcode_service import assess_barcode_fit, validate_barcode_data


class BarcodeSettingsView(QWidget):
    """Configure Zone 3 barcode symbology, rotation, quiet zone, policy, and scan preview."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_from_settings()
        self._ctrl.settings_changed.connect(self._load_from_settings)

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setObjectName("TransparentContainer")
        root = QHBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)

        # LEFT: Configuration card
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        cc = QVBoxLayout(cfg_card)
        cc.setContentsMargins(18, 16, 18, 16)
        cc.setSpacing(12)

        t = QLabel("Zone 3 — Barcode Configuration")
        t.setObjectName("SectionTitle")
        sub = QLabel(
            "Barcodes are entered in the Barcode No. column on the same product row. "
            "SmartLabel never generates a barcode from Item No."
        )
        sub.setObjectName("PageSubtitle")
        sub.setWordWrap(True)
        cc.addWidget(t)
        cc.addWidget(sub)

        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

        self._enabled_chk = QCheckBox("Enable barcode printing in Zone 3")
        self._src_lbl = QLabel("Product Master Barcode No. column (Read-Only)")
        self._src_lbl.setStyleSheet("font-weight: 700; color: #0037B0; background: transparent;")

        self._format_combo = QComboBox()
        self._format_combo.addItem("Code 128", BarcodeFormat.CODE128.value)
        self._format_combo.addItem("Code 39", BarcodeFormat.CODE39.value)
        self._format_combo.addItem("EAN-13 (13 digits + check digit)", BarcodeFormat.EAN13.value)
        self._format_combo.addItem("QR Code (Optional)", BarcodeFormat.QR.value)

        self._rot_combo = QComboBox()
        self._rot_combo.addItem("90° Anticlockwise (Vertical Bars — Default)", BarcodeRotation.DEG_90_CCW.value)
        self._rot_combo.addItem("0° (Horizontal)", BarcodeRotation.DEG_0.value)
        self._rot_combo.addItem("180° (Inverted)", BarcodeRotation.DEG_180.value)
        self._rot_combo.addItem("90° Clockwise", BarcodeRotation.DEG_90_CW.value)

        self._pos_combo = QComboBox()
        self._pos_combo.addItem("Right Side of Zone 2 (Default)", BarcodePosition.RIGHT.value)
        self._pos_combo.addItem("Left Side of Zone 2", BarcodePosition.LEFT.value)

        self._zone_w = self._dspin(8.0, 45.0, 0.5, " mm")
        self._gap_mm = self._dspin(0.5, 12.0, 0.5, " mm")
        self._quiet_mm = self._dspin(1.0, 10.0, 0.5, " mm")
        self._mod_w = self._dspin(0.20, 1.50, 0.05, " mm")
        self._margin_side = self._dspin(0.5, 10.0, 0.5, " mm")
        self._margin_tb = self._dspin(0.5, 10.0, 0.5, " mm")
        self._hri_chk = QCheckBox("Display human-readable barcode number")
        self._policy_combo = QComboBox()
        self._policy_combo.addItem(
            "Warn operator & print without barcode",
            MissingBarcodePolicy.WARN_AND_PRINT_WITHOUT.value,
        )
        self._policy_combo.addItem(
            "Block printing when barcode is missing or invalid",
            MissingBarcodePolicy.BLOCK_PRINT.value,
        )

        form.addRow("", self._enabled_chk)
        form.addRow("Barcode Source:", self._src_lbl)
        form.addRow("Barcode Type:", self._format_combo)
        form.addRow("Rotation:", self._rot_combo)
        form.addRow("Zone 3 Position:", self._pos_combo)
        form.addRow("Zone 3 Width:", self._zone_w)
        form.addRow("Gap from Zone 2:", self._gap_mm)
        form.addRow("Quiet Zone:", self._quiet_mm)
        form.addRow("Module Width:", self._mod_w)
        form.addRow("Side Margin:", self._margin_side)
        form.addRow("Top/Bottom Margin:", self._margin_tb)
        form.addRow("", self._hri_chk)
        form.addRow("Missing Barcode Policy:", self._policy_combo)
        cc.addLayout(form)

        self._save_btn = QPushButton("Save Barcode Settings")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._save)
        cc.addWidget(self._save_btn)
        cc.addStretch(1)
        root.addWidget(cfg_card, stretch=1)

        # RIGHT: Live Barcode Preview & Scan Validation
        prev_card = QFrame()
        prev_card.setObjectName("Card")
        pc = QVBoxLayout(prev_card)
        pc.setContentsMargins(18, 16, 18, 16)
        pc.setSpacing(12)

        phdr = QHBoxLayout()
        pt = QLabel("Barcode Validation & Preview")
        pt.setObjectName("SectionTitle")
        self._fit_badge = StatusBadge("Checking", "neutral")
        phdr.addWidget(pt)
        phdr.addStretch(1)
        phdr.addWidget(self._fit_badge)
        pc.addLayout(phdr)

        test_row = QHBoxLayout()
        self._test_input = QLineEdit("8901234501290")
        self._test_input.setPlaceholderText("Enter a real assigned barcode to validate...")
        self._test_input.textChanged.connect(self._refresh_preview)
        test_row.addWidget(QLabel("Test Value:"))
        test_row.addWidget(self._test_input, stretch=1)
        pc.addLayout(test_row)

        self._preview_lbl = QLabel("Barcode preview")
        self._preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_lbl.setMinimumSize(280, 320)
        self._preview_lbl.setStyleSheet(
            "background-color: #FFFFFF; border: 1px solid #CBD5E1; border-radius: 10px;"
        )
        pc.addWidget(self._preview_lbl, stretch=1)

        self._diag_lbl = QLabel("")
        self._diag_lbl.setWordWrap(True)
        self._diag_lbl.setObjectName("PageSubtitle")
        pc.addWidget(self._diag_lbl)
        root.addWidget(prev_card, stretch=1)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        for w in (self._zone_w, self._gap_mm, self._quiet_mm, self._mod_w, self._margin_side, self._margin_tb):
            w.valueChanged.connect(self._refresh_preview)
        for cb in (self._format_combo, self._rot_combo, self._pos_combo):
            cb.currentIndexChanged.connect(self._refresh_preview)
        self._hri_chk.toggled.connect(self._refresh_preview)

    @staticmethod
    def _dspin(min_v: float, max_v: float, step: float, suffix: str) -> QDoubleSpinBox:
        sp = QDoubleSpinBox()
        sp.setRange(min_v, max_v)
        sp.setSingleStep(step)
        sp.setSuffix(suffix)
        return sp

    def _load_from_settings(self) -> None:
        bc = self._ctrl.settings.layout.barcode
        self._enabled_chk.setChecked(bc.enabled)
        self._format_combo.setCurrentIndex(max(0, self._format_combo.findData(bc.format.value)))
        self._rot_combo.setCurrentIndex(max(0, self._rot_combo.findData(bc.rotation.value)))
        self._pos_combo.setCurrentIndex(max(0, self._pos_combo.findData(bc.position.value)))
        self._zone_w.setValue(bc.zone_width_mm)
        self._gap_mm.setValue(bc.gap_from_body_mm)
        self._quiet_mm.setValue(bc.quiet_zone_mm)
        self._mod_w.setValue(bc.module_width_mm)
        self._margin_side.setValue(bc.margin_side_mm)
        self._margin_tb.setValue(bc.margin_top_mm)
        self._hri_chk.setChecked(bc.show_human_readable)
        self._policy_combo.setCurrentIndex(max(0, self._policy_combo.findData(bc.missing_policy.value)))
        self._refresh_preview()

    def _collect_config(self) -> BarcodeConfig:
        return BarcodeConfig(
            enabled=self._enabled_chk.isChecked(),
            format=BarcodeFormat(self._format_combo.currentData()),
            rotation=BarcodeRotation(int(self._rot_combo.currentData())),
            position=BarcodePosition(self._pos_combo.currentData()),
            zone_width_mm=float(self._zone_w.value()),
            gap_from_body_mm=float(self._gap_mm.value()),
            quiet_zone_mm=float(self._quiet_mm.value()),
            module_width_mm=float(self._mod_w.value()),
            margin_side_mm=float(self._margin_side.value()),
            margin_top_mm=float(self._margin_tb.value()),
            margin_bottom_mm=float(self._margin_tb.value()),
            show_human_readable=self._hri_chk.isChecked(),
            missing_policy=MissingBarcodePolicy(self._policy_combo.currentData()),
        )

    def _refresh_preview(self) -> None:
        cfg = self._collect_config()
        data = self._test_input.text().strip()
        zone_h = self._ctrl.settings.layout.sticker_height_mm - self._ctrl.settings.layout.header_height_mm
        valid, err = validate_barcode_data(data, cfg.format)
        if not valid:
            self._fit_badge.set_status("Invalid Data", "error")
            self._diag_lbl.setText(err or "Invalid barcode data.")
            self._preview_lbl.setPixmap(QPixmap())
            self._preview_lbl.setText(err or "Invalid barcode")
            return

        fits, eff_mod, warn = assess_barcode_fit(data, cfg, cfg.zone_width_mm, zone_h)
        if fits:
            self._fit_badge.set_status("Scannable Fit", "success")
            self._diag_lbl.setText(
                f"Format: {cfg.format.value.upper()} • Effective module: {eff_mod:.2f} mm • "
                f"Zone 3: {cfg.zone_width_mm:g} × {zone_h:g} mm • Verify with physical scanner after printing."
            )
        else:
            self._fit_badge.set_status("Fit Warning", "warning")
            self._diag_lbl.setText(warn or "Barcode may be too tight to scan reliably.")

        px_per_mm = 7.0
        w_px = max(40, round((cfg.zone_width_mm - 2 * cfg.margin_side_mm) * px_per_mm))
        h_px = max(40, round((zone_h - cfg.margin_top_mm - cfg.margin_bottom_mm) * px_per_mm))
        try:
            img = self._ctrl.barcode_service.render_barcode_image(data, cfg, w_px, h_px, px_per_mm).convert("RGB")
            qimg = QImage(img.tobytes("raw", "RGB"), img.width, img.height, img.width * 3, QImage.Format.Format_RGB888).copy()
            self._preview_lbl.setText("")
            self._preview_lbl.setPixmap(QPixmap.fromImage(qimg))
        except Exception as exc:
            self._preview_lbl.setPixmap(QPixmap())
            self._preview_lbl.setText(str(exc))

    def _save(self) -> None:
        try:
            self._ctrl.update_barcode_config(self._collect_config(), persist=True)
            QMessageBox.information(self, "Barcode Settings", "Barcode settings saved.")
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Save Failed", exc.user_message)
