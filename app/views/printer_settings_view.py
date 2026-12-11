"""TSC & Windows Printer Settings view."""

from __future__ import annotations

from typing import Optional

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
from models.printer import MediaSensorType, MonochromePrintMode, PrinterBackend


class PrinterSettingsView(QWidget):
    """Discover Windows printers, configure TSC TSPL/Driver parameters, test & calibrate."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self.refresh_printers()
        self._load_from_settings()

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Device selection card
        dev_card = QFrame()
        dev_card.setObjectName("Card")
        dc = QVBoxLayout(dev_card)
        dc.setContentsMargins(16, 14, 16, 14)
        dc.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("TSC & Windows Printer Selection")
        title.setObjectName("SectionTitle")
        self._status_badge = StatusBadge("Checking...", "neutral")
        self._refresh_btn = QPushButton("Refresh Printers")
        hdr.addWidget(title)
        hdr.addStretch(1)
        hdr.addWidget(self._status_badge)
        hdr.addWidget(self._refresh_btn)
        dc.addLayout(hdr)

        sel_row = QHBoxLayout()
        self._printer_combo = QComboBox()
        self._printer_combo.currentIndexChanged.connect(self._update_selected_printer_info)
        sel_row.addWidget(QLabel("Target Printer:"))
        sel_row.addWidget(self._printer_combo, stretch=1)
        dc.addLayout(sel_row)

        self._printer_meta_label = QLabel("Select a printer installed on Windows.")
        self._printer_meta_label.setObjectName("PageSubtitle")
        dc.addWidget(self._printer_meta_label)
        root.addWidget(dev_card)

        # Parameters card
        param_card = QFrame()
        param_card.setObjectName("Card")
        pc = QVBoxLayout(param_card)
        pc.setContentsMargins(16, 14, 16, 14)
        pc.setSpacing(10)

        p_title = QLabel("Media, TSPL & Driver Parameters (Default 100 × 60 mm Landscape)")
        p_title.setObjectName("SectionTitle")
        pc.addWidget(p_title)

        form = QFormLayout()
        form.setSpacing(8)

        self._backend_combo = QComboBox()
        self._backend_combo.addItem("Auto (TSPL2 for TSC, Windows Driver Fallback)", PrinterBackend.AUTO.value)
        self._backend_combo.addItem("TSPL2 Raw Spooler Commands", PrinterBackend.TSPL.value)
        self._backend_combo.addItem("Windows Printer Driver", PrinterBackend.WINDOWS_DRIVER.value)

        self._dpi_combo = QComboBox()
        self._dpi_combo.addItem("203 DPI (8 dots/mm - Standard TSC)", 203)
        self._dpi_combo.addItem("300 DPI (11.8 dots/mm - High Res TSC)", 300)

        self._width_spin = QDoubleSpinBox()
        self._width_spin.setRange(20.0, 200.0)
        self._width_spin.setSuffix(" mm")

        self._height_spin = QDoubleSpinBox()
        self._height_spin.setRange(15.0, 200.0)
        self._height_spin.setSuffix(" mm")

        self._sensor_combo = QComboBox()
        self._sensor_combo.addItem("Gap Sensor (Die-Cut Labels)", MediaSensorType.GAP.value)
        self._sensor_combo.addItem("Black Mark Sensor", MediaSensorType.BLACK_MARK.value)
        self._sensor_combo.addItem("Continuous Media", MediaSensorType.CONTINUOUS.value)

        self._gap_spin = QDoubleSpinBox()
        self._gap_spin.setRange(0.0, 20.0)
        self._gap_spin.setSuffix(" mm")

        self._bline_spin = QDoubleSpinBox()
        self._bline_spin.setRange(0.0, 20.0)
        self._bline_spin.setSuffix(" mm")

        self._speed_spin = QSpinBox()
        self._speed_spin.setRange(1, 14)

        self._darkness_spin = QSpinBox()
        self._darkness_spin.setRange(0, 15)

        self._off_x_spin = QDoubleSpinBox()
        self._off_x_spin.setRange(-20.0, 20.0)
        self._off_x_spin.setSingleStep(0.5)
        self._off_x_spin.setSuffix(" mm")

        self._off_y_spin = QDoubleSpinBox()
        self._off_y_spin.setRange(-20.0, 20.0)
        self._off_y_spin.setSingleStep(0.5)
        self._off_y_spin.setSuffix(" mm")

        self._mono_mode_combo = QComboBox()
        self._mono_mode_combo.addItem(
            "Pre-Printed Coloured Header Stock (print dark text only in Zone A)",
            MonochromePrintMode.PREPRINTED_HEADER.value,
        )
        self._mono_mode_combo.addItem(
            "Plain White Thermal Stock (print Zone A as black thermal banner)",
            MonochromePrintMode.FULL_THERMAL_WITH_BANNER.value,
        )

        self._confirm_chk = QCheckBox("Require explicit operator confirmation before printing")
        self._simulate_chk = QCheckBox(
            "Allow offline Simulation Mode when no physical TSC printer is attached"
        )

        form.addRow("Printing Backend:", self._backend_combo)
        form.addRow("Printer Resolution:", self._dpi_combo)
        form.addRow("Label Width:", self._width_spin)
        form.addRow("Label Height:", self._height_spin)
        form.addRow("Media Sensor:", self._sensor_combo)
        form.addRow("Label Gap:", self._gap_spin)
        form.addRow("Black Mark Thickness:", self._bline_spin)
        form.addRow("Print Speed (1–14):", self._speed_spin)
        form.addRow("Print Darkness / Density (0–15):", self._darkness_spin)
        form.addRow("Horizontal Offset X:", self._off_x_spin)
        form.addRow("Vertical Offset Y:", self._off_y_spin)
        form.addRow("Thermal Stock Mode:", self._mono_mode_combo)
        form.addRow("", self._confirm_chk)
        form.addRow("", self._simulate_chk)
        pc.addLayout(form)

        btn_row = QHBoxLayout()
        self._save_btn = QPushButton("Save Printer Settings")
        self._save_btn.setObjectName("PrimaryButton")
        self._test_print_btn = QPushButton("Send Test Print (100×60)")
        self._calibrate_btn = QPushButton("Calibrate Media Sensor")
        self._inspect_tspl_btn = QPushButton("Inspect TSPL Commands")
        btn_row.addWidget(self._save_btn)
        btn_row.addWidget(self._test_print_btn)
        btn_row.addWidget(self._calibrate_btn)
        btn_row.addWidget(self._inspect_tspl_btn)
        pc.addLayout(btn_row)
        root.addWidget(param_card)

        # TSPL Diagnostic console
        tspl_card = QFrame()
        tspl_card.setObjectName("Card")
        tl = QVBoxLayout(tspl_card)
        tl.setContentsMargins(16, 14, 16, 14)
        tl.addWidget(QLabel("TSPL Command & Diagnostic Preview"))
        self._tspl_console = QPlainTextEdit()
        self._tspl_console.setReadOnly(True)
        self._tspl_console.setMinimumHeight(150)
        self._tspl_console.setPlaceholderText("Click 'Inspect TSPL Commands' to view generated TSPL2 output...")
        tl.addWidget(self._tspl_console)
        root.addWidget(tspl_card)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self._refresh_btn.clicked.connect(self.refresh_printers)
        self._save_btn.clicked.connect(self._save_settings)
        self._test_print_btn.clicked.connect(self._run_test_print)
        self._calibrate_btn.clicked.connect(self._run_calibration)
        self._inspect_tspl_btn.clicked.connect(self._inspect_tspl)

    def refresh_printers(self) -> None:
        current = self._ctrl.settings.printer.printer_name
        self._printer_combo.clear()
        self._printer_combo.addItem("— Select Windows Printer —", "")
        printers = self._ctrl.printer_manager.discover_printers()
        for info in printers:
            tag = " [TSC]" if info.likely_tsc else ""
            label = f"{info.name}{tag} ({info.status_text})"
            self._printer_combo.addItem(label, info.name)
        if current:
            idx = self._printer_combo.findData(current)
            if idx >= 0:
                self._printer_combo.setCurrentIndex(idx)
        self._update_selected_printer_info()

    def _update_selected_printer_info(self) -> None:
        name = str(self._printer_combo.currentData() or "")
        if not name:
            self._status_badge.set_status("No Printer", "warning")
            self._printer_meta_label.setText("Select a printer or enable Simulation Mode for offline testing.")
            return
        info = self._ctrl.printer_manager.get_printer_status(name)
        if info is None:
            self._status_badge.set_status("Disconnected", "error")
            self._printer_meta_label.setText(f"Printer '{name}' is not available on Windows.")
            return
        self._status_badge.set_status(
            info.status_text,
            "success" if info.is_online else "error",
        )
        self._printer_meta_label.setText(
            f"Driver: {info.driver_name or 'N/A'}  •  Port: {info.port or 'N/A'}  •  "
            f"TSC Detected: {'Yes' if info.likely_tsc else 'No (Driver Fallback Ready)'}"
        )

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
        self._mono_mode_combo.setCurrentIndex(
            max(0, self._mono_mode_combo.findData(p.monochrome_mode.value))
        )
        self._confirm_chk.setChecked(p.confirm_before_print)
        self._simulate_chk.setChecked(p.simulate_if_no_printer)

    def _collect_printer_config(self):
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
        p.monochrome_mode = MonochromePrintMode(self._mono_mode_combo.currentData())
        p.confirm_before_print = self._confirm_chk.isChecked()
        p.simulate_if_no_printer = self._simulate_chk.isChecked()
        return s

    def _save_settings(self) -> None:
        s = self._collect_printer_config()
        self._ctrl.save_settings(s)
        self._update_selected_printer_info()
        QMessageBox.information(self, "Printer Settings", "Printer settings saved.")

    def _run_test_print(self) -> None:
        cfg = self._collect_printer_config().printer
        try:
            res = self._ctrl.printer_manager.test_print(cfg)
            if res.tspl_preview:
                self._tspl_console.setPlainText(res.tspl_preview)
            QMessageBox.information(self, "Test Print", res.message)
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Test Print Failed", exc.user_message)

    def _run_calibration(self) -> None:
        cfg = self._collect_printer_config().printer
        try:
            res = self._ctrl.printer_manager.calibrate(cfg)
            if res.tspl_preview:
                self._tspl_console.setPlainText(res.tspl_preview)
            QMessageBox.information(self, "Calibration", res.message)
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Calibration Failed", exc.user_message)

    def _inspect_tspl(self) -> None:
        cfg = self._collect_printer_config().printer
        plan = self._ctrl.current_plan
        if plan is None:
            self._tspl_console.setPlainText(
                "\n".join(self._ctrl.printer_manager._tsc.build_setup_header(cfg))
                + "\n; Look up a product on Dashboard to inspect full sticker coordinates."
            )
            return
        text = self._ctrl.printer_manager.get_tspl_diagnostic_text(plan, 1, cfg)
        self._tspl_console.setPlainText(text)
