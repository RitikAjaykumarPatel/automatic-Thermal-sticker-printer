"""Modernized TSC & Windows Printer Settings view with collapsible Advanced section."""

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
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from models.exceptions import SmartLabelError
from models.printer import MediaSensorType, PrinterBackend


class PrinterSettingsView(QWidget):
    """Discover printers, configure TSC TSPL/Driver parameters, test & calibrate."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self.refresh_printers()
        self._load_from_settings()
        self._ctrl.settings_changed.connect(self._on_external_settings_changed)

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setObjectName("TransparentContainer")
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Selected Printer Card
        dev_card = QFrame()
        dev_card.setObjectName("Card")
        dc = QVBoxLayout(dev_card)
        dc.setContentsMargins(18, 16, 18, 16)
        dc.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("Selected Printer")
        title.setObjectName("SectionTitle")
        self._status_badge = StatusBadge("Checking...", "neutral")
        hdr.addWidget(title)
        hdr.addStretch(1)
        hdr.addWidget(self._status_badge)
        dc.addLayout(hdr)

        sel_row = QHBoxLayout()
        sel_row.setSpacing(10)
        self._printer_combo = QComboBox()
        self._printer_combo.currentIndexChanged.connect(self._update_selected_printer_info)
        self._refresh_btn = QPushButton("Refresh")
        sel_row.addWidget(self._printer_combo, stretch=1)
        sel_row.addWidget(self._refresh_btn)
        dc.addLayout(sel_row)

        self._printer_meta_label = QLabel(
            "Select an installed Windows printer driver for a suitable pre-cut thermal label printer."
        )
        self._printer_meta_label.setObjectName("PageSubtitle")
        self._printer_meta_label.setWordWrap(True)
        dc.addWidget(self._printer_meta_label)
        root.addWidget(dev_card)

        # Basic Settings Card
        basic_card = QFrame()
        basic_card.setObjectName("Card")
        bc = QVBoxLayout(basic_card)
        bc.setContentsMargins(18, 16, 18, 16)
        bc.setSpacing(12)

        b_title = QLabel("Basic Settings")
        b_title.setObjectName("SectionTitle")
        bc.addWidget(b_title)

        bform = QFormLayout()
        bform.setHorizontalSpacing(14)
        bform.setVerticalSpacing(10)
        bform.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        bform.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        size_lbl = QLabel("100 × 60 mm (Landscape • Monochrome Black on White)")
        size_lbl.setObjectName("LineContentText")

        self._sensor_combo = QComboBox()
        self._sensor_combo.setMinimumWidth(320)
        self._sensor_combo.addItem("Gap Sensor (Standard Die-Cut Labels)", MediaSensorType.GAP.value)
        self._sensor_combo.addItem("Black Mark Sensor", MediaSensorType.BLACK_MARK.value)
        self._sensor_combo.addItem("Continuous Media", MediaSensorType.CONTINUOUS.value)

        self._speed_spin = QSpinBox()
        self._speed_spin.setRange(1, 14)
        self._speed_spin.setMinimumWidth(140)

        self._darkness_spin = QSpinBox()
        self._darkness_spin.setRange(0, 15)
        self._darkness_spin.setMinimumWidth(140)

        self._confirm_chk = QCheckBox("Require explicit operator confirmation before printing")
        self._simulate_chk = QCheckBox("Allow offline Simulation Mode when no printer is attached")

        bform.addRow("Sticker Size:", size_lbl)
        bform.addRow("Label Sensor Type:", self._sensor_combo)
        bform.addRow("Print Speed (1–14):", self._speed_spin)
        bform.addRow("Print Darkness (0–15):", self._darkness_spin)
        bform.addRow("", self._confirm_chk)
        bform.addRow("", self._simulate_chk)
        bc.addLayout(bform)

        btn_row = QHBoxLayout()
        self._save_btn = QPushButton("Save Printer Settings")
        self._save_btn.setObjectName("PrimaryButton")
        self._test_print_btn = QPushButton("Send Test Print")
        self._calibrate_btn = QPushButton("Calibrate Sensor")
        btn_row.addWidget(self._save_btn)
        btn_row.addWidget(self._test_print_btn)
        btn_row.addWidget(self._calibrate_btn)
        btn_row.addStretch(1)
        bc.addLayout(btn_row)
        root.addWidget(basic_card)

        # Collapsible Advanced Settings Card
        adv_card = QFrame()
        adv_card.setObjectName("Card")
        ac = QVBoxLayout(adv_card)
        ac.setContentsMargins(18, 14, 18, 14)
        ac.setSpacing(10)

        adv_hdr = QHBoxLayout()
        at_box = QVBoxLayout()
        at = QLabel("Advanced Settings")
        at.setObjectName("SectionTitle")
        asub = QLabel("Print offsets, resolution (DPI), backend, and TSPL diagnostics (hidden by default).")
        asub.setObjectName("PageSubtitle")
        at_box.addWidget(at)
        at_box.addWidget(asub)
        self._adv_toggle = QPushButton("Show Advanced ▾")
        self._adv_toggle.setCheckable(True)
        adv_hdr.addLayout(at_box)
        adv_hdr.addStretch(1)
        adv_hdr.addWidget(self._adv_toggle)
        ac.addLayout(adv_hdr)

        self._adv_panel = QWidget()
        self._adv_panel.setObjectName("TransparentContainer")
        self._adv_panel.setVisible(False)
        ap = QVBoxLayout(self._adv_panel)
        ap.setContentsMargins(0, 8, 0, 0)
        ap.setSpacing(10)

        aform = QFormLayout()
        aform.setHorizontalSpacing(14)
        aform.setVerticalSpacing(10)
        aform.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        aform.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self._backend_combo = QComboBox()
        self._backend_combo.setMinimumWidth(340)
        self._backend_combo.addItem("Windows Printer Driver (Recommended Default)", PrinterBackend.WINDOWS_DRIVER.value)
        self._backend_combo.addItem("Auto (TSPL2 for TSC, Windows Driver Fallback)", PrinterBackend.AUTO.value)
        self._backend_combo.addItem("TSPL2 Raw Spooler Commands (Optional)", PrinterBackend.TSPL.value)

        self._dpi_combo = QComboBox()
        self._dpi_combo.setMinimumWidth(340)
        self._dpi_combo.addItem("203 DPI (8 dots/mm)", 203)
        self._dpi_combo.addItem("300 DPI (11.8 dots/mm)", 300)

        self._width_spin = QDoubleSpinBox()
        self._width_spin.setRange(20.0, 200.0)
        self._width_spin.setSuffix(" mm")
        self._width_spin.setMinimumWidth(140)
        self._height_spin = QDoubleSpinBox()
        self._height_spin.setRange(15.0, 200.0)
        self._height_spin.setSuffix(" mm")
        self._height_spin.setMinimumWidth(140)
        self._gap_spin = QDoubleSpinBox()
        self._gap_spin.setRange(0.0, 20.0)
        self._gap_spin.setSuffix(" mm")
        self._gap_spin.setMinimumWidth(140)
        self._bline_spin = QDoubleSpinBox()
        self._bline_spin.setRange(0.0, 20.0)
        self._bline_spin.setSuffix(" mm")
        self._bline_spin.setMinimumWidth(140)
        self._off_x_spin = QDoubleSpinBox()
        self._off_x_spin.setRange(-20.0, 20.0)
        self._off_x_spin.setSingleStep(0.5)
        self._off_x_spin.setSuffix(" mm")
        self._off_x_spin.setMinimumWidth(140)
        self._off_y_spin = QDoubleSpinBox()
        self._off_y_spin.setRange(-20.0, 20.0)
        self._off_y_spin.setSingleStep(0.5)
        self._off_y_spin.setSuffix(" mm")
        self._off_y_spin.setMinimumWidth(140)

        aform.addRow("Printing Backend:", self._backend_combo)
        aform.addRow("Resolution:", self._dpi_combo)
        aform.addRow("Label Width:", self._width_spin)
        aform.addRow("Label Height:", self._height_spin)
        aform.addRow("Label Gap:", self._gap_spin)
        aform.addRow("Black Mark Thickness:", self._bline_spin)
        aform.addRow("Print Offset X:", self._off_x_spin)
        aform.addRow("Print Offset Y:", self._off_y_spin)
        ap.addLayout(aform)

        self._inspect_tspl_btn = QPushButton("Inspect TSPL Commands")
        ap.addWidget(self._inspect_tspl_btn)
        self._tspl_console = QPlainTextEdit()
        self._tspl_console.setReadOnly(True)
        self._tspl_console.setMinimumHeight(140)
        self._tspl_console.setPlaceholderText("Click 'Inspect TSPL Commands' to view generated TSPL2 diagnostics...")
        ap.addWidget(self._tspl_console)
        ac.addWidget(self._adv_panel)
        root.addWidget(adv_card)
        root.addStretch(1)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self._adv_toggle.toggled.connect(self._toggle_advanced)
        self._refresh_btn.clicked.connect(self.refresh_printers)
        self._save_btn.clicked.connect(self._save_settings)
        self._test_print_btn.clicked.connect(self._run_test_print)
        self._calibrate_btn.clicked.connect(self._run_calibration)
        self._inspect_tspl_btn.clicked.connect(self._inspect_tspl)

    def _toggle_advanced(self, checked: bool) -> None:
        self._adv_panel.setVisible(checked)
        self._adv_toggle.setText("Hide Advanced ▴" if checked else "Show Advanced ▾")

    def refresh_printers(self) -> None:
        current = self._ctrl.settings.printer.printer_name
        self._printer_combo.clear()
        self._printer_combo.addItem("— Select Windows Printer —", "")
        for info in self._ctrl.printer_manager.discover_printers():
            self._printer_combo.addItem(f"{info.name} ({info.status_text})", info.name)
        if current:
            idx = self._printer_combo.findData(current)
            if idx >= 0:
                self._printer_combo.setCurrentIndex(idx)
        self._update_selected_printer_info()

    def refresh_theme_styles(self) -> None:
        self._status_badge.refresh_theme()

    def _update_selected_printer_info(self) -> None:
        name = str(self._printer_combo.currentData() or "")
        if not name:
            self._status_badge.set_status("No Printer", "warning")
            self._printer_meta_label.setText(
                "Select an installed Windows printer driver, or enable Simulation Mode. "
                "Compatibility depends on printer model, driver, and label stock configuration."
            )
            return
        info = self._ctrl.printer_manager.get_printer_status(name)
        if info is None:
            self._status_badge.set_status("Disconnected", "error")
            self._printer_meta_label.setText(f"Printer '{name}' is not available on Windows.")
            return
        self._status_badge.set_status(
            "Connected & Ready" if info.is_online else info.status_text,
            "success" if info.is_online else "error",
        )
        self._printer_meta_label.setText(
            f"Driver: {info.driver_name or 'N/A'}  •  Port: {info.port or 'N/A'}  •  "
            "Ensure driver paper size is configured for 100 × 60 mm pre-cut labels."
        )

    def _on_external_settings_changed(self) -> None:
        self.refresh_printers()
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        p = self._ctrl.settings.printer
        self._backend_combo.setCurrentIndex(max(0, self._backend_combo.findData(p.backend.value)))
        self._dpi_combo.setCurrentIndex(max(0, self._dpi_combo.findData(p.dpi)))
        self._width_spin.setValue(p.label_width_mm)
        self._height_spin.setValue(p.label_height_mm)
        self._sensor_combo.setCurrentIndex(max(0, self._sensor_combo.findData(p.sensor_type.value)))
        self._gap_spin.setValue(p.gap_mm)
        self._bline_spin.setValue(p.black_mark_mm)
        self._speed_spin.setValue(p.speed)
        self._darkness_spin.setValue(p.darkness)
        self._off_x_spin.setValue(p.offset_x_mm)
        self._off_y_spin.setValue(p.offset_y_mm)
        self._confirm_chk.setChecked(p.confirm_before_print)
        self._simulate_chk.setChecked(p.simulate_if_no_printer)

    def _collect_settings(self):
        s = self._ctrl.settings.model_copy(deep=True)
        p = s.printer
        p.printer_name = str(self._printer_combo.currentData() or "")
        p.backend = PrinterBackend(self._backend_combo.currentData())
        p.dpi = int(self._dpi_combo.currentData() or 203)
        p.label_width_mm = float(self._width_spin.value())
        p.label_height_mm = float(self._height_spin.value())
        p.sensor_type = MediaSensorType(self._sensor_combo.currentData())
        p.gap_mm = float(self._gap_spin.value())
        p.black_mark_mm = float(self._bline_spin.value())
        p.speed = int(self._speed_spin.value())
        p.darkness = int(self._darkness_spin.value())
        p.offset_x_mm = float(self._off_x_spin.value())
        p.offset_y_mm = float(self._off_y_spin.value())
        p.confirm_before_print = self._confirm_chk.isChecked()
        p.simulate_if_no_printer = self._simulate_chk.isChecked()
        return s

    def _save_settings(self) -> None:
        try:
            self._ctrl.save_settings(self._collect_settings(), audit_action="Printer Settings Updated")
            self._update_selected_printer_info()
            QMessageBox.information(self, "Printer Settings", "Printer settings saved.")
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Save Failed", exc.user_message)

    def _run_test_print(self) -> None:
        cfg = self._collect_settings().printer
        try:
            res = self._ctrl.printer_manager.test_print(cfg)
            if res.tspl_preview:
                self._tspl_console.setPlainText(res.tspl_preview)
            QMessageBox.information(self, "Test Print", res.message)
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Test Print Failed", exc.user_message)

    def _run_calibration(self) -> None:
        cfg = self._collect_settings().printer
        try:
            res = self._ctrl.printer_manager.calibrate(cfg)
            if res.tspl_preview:
                self._tspl_console.setPlainText(res.tspl_preview)
            QMessageBox.information(self, "Calibration", res.message)
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Calibration Failed", exc.user_message)

    def _inspect_tspl(self) -> None:
        cfg = self._collect_settings().printer
        plan = self._ctrl.current_plan
        if plan is None:
            self._tspl_console.setPlainText(
                "\n".join(self._ctrl.printer_manager._tsc.build_setup_header(cfg))  # noqa: SLF001
                + "\n; Search a product on Print Stickers to inspect full 3-zone coordinates."
            )
            return
        self._tspl_console.setPlainText(self._ctrl.printer_manager.get_tspl_diagnostic_text(plan, 1, cfg))
