"""Data Source view: Excel Mode configuration + eCCOUNT ERP Mode setup."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QDoubleSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from config.constants import DEFAULT_COLUMN_HEADERS, LOGICAL_FIELDS
from data_sources.erp_source import ERPDataSource
from data_sources.excel_source import ExcelDataSource
from data_sources.mock_erp_source import MockERPDataSource
from models.exceptions import SmartLabelError
from models.settings import DataSourceMode, ERPAuthType


class DataSourceView(QWidget):
    """Configure Excel workbook/worksheet/column mapping and eCCOUNT ERP adapter."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._col_inputs: dict[str, QLineEdit] = {}
        self._erp_field_inputs: dict[str, QLineEdit] = {}
        self._build_ui()
        self._load_from_settings()

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)

        # Active mode selector card
        mode_card = QFrame()
        mode_card.setObjectName("Card")
        mc = QHBoxLayout(mode_card)
        mc.setContentsMargins(16, 14, 16, 14)
        mc.setSpacing(12)
        mc_title = QLabel("Active Data Source Mode")
        mc_title.setObjectName("SectionTitle")
        self._mode_combo = QComboBox()
        self._mode_combo.addItem("Excel Workbook Mode (Offline / Local)", DataSourceMode.EXCEL.value)
        self._mode_combo.addItem("Mock ERP Mode (eCCOUNT Simulator)", DataSourceMode.MOCK_ERP.value)
        self._mode_combo.addItem("eCCOUNT ERP Mode (Local Office Server)", DataSourceMode.ERP.value)
        self._active_status_badge = StatusBadge("Not Tested", "neutral")
        self._apply_mode_btn = QPushButton("Save & Activate Selected Mode")
        self._apply_mode_btn.setObjectName("PrimaryButton")
        self._apply_mode_btn.clicked.connect(self._save_all_and_activate)
        mc.addWidget(mc_title)
        mc.addWidget(self._mode_combo, stretch=1)
        mc.addWidget(self._active_status_badge)
        mc.addWidget(self._apply_mode_btn)
        root.addWidget(mode_card)

        # EXCEL CONFIGURATION CARD
        excel_card = QFrame()
        excel_card.setObjectName("Card")
        ex = QVBoxLayout(excel_card)
        ex.setContentsMargins(16, 14, 16, 14)
        ex.setSpacing(12)

        ex_hdr = QHBoxLayout()
        ex_title = QLabel("Excel Mode Configuration (Read-Only, Never Modifies Source Workbook)")
        ex_title.setObjectName("SectionTitle")
        self._excel_test_btn = QPushButton("Test Excel Workbook")
        self._excel_dup_btn = QPushButton("Scan Duplicate Plans")
        ex_hdr.addWidget(ex_title)
        ex_hdr.addStretch(1)
        ex_hdr.addWidget(self._excel_dup_btn)
        ex_hdr.addWidget(self._excel_test_btn)
        ex.addLayout(ex_hdr)

        wb_row = QHBoxLayout()
        wb_row.setSpacing(8)
        self._wb_path_input = QLineEdit()
        self._wb_path_input.setPlaceholderText("Select an .xlsx or .xlsm product workbook...")
        self._browse_wb_btn = QPushButton("Browse Workbook...")
        self._sheet_combo = QComboBox()
        self._sheet_combo.setMinimumWidth(180)
        self._has_header_chk = QCheckBox("First row contains headers")
        self._has_header_chk.setChecked(True)
        wb_row.addWidget(QLabel("Workbook:"))
        wb_row.addWidget(self._wb_path_input, stretch=1)
        wb_row.addWidget(self._browse_wb_btn)
        wb_row.addWidget(QLabel("Worksheet:"))
        wb_row.addWidget(self._sheet_combo)
        wb_row.addWidget(self._has_header_chk)
        ex.addLayout(wb_row)

        # Column mapping grid
        map_label = QLabel(
            "Column Mapping (enter header name, column letter like 'A', or 1-based column number like '1'):"
        )
        map_label.setObjectName("PageSubtitle")
        ex.addWidget(map_label)

        map_grid = QGridLayout()
        map_grid.setSpacing(8)
        for idx, field in enumerate(LOGICAL_FIELDS):
            row = idx // 3
            col = (idx % 3) * 2
            lbl = QLabel(f"{DEFAULT_COLUMN_HEADERS[field]}:")
            lbl.setObjectName("FieldLabel")
            inp = QLineEdit()
            inp.setPlaceholderText(DEFAULT_COLUMN_HEADERS[field])
            self._col_inputs[field] = inp
            map_grid.addWidget(lbl, row, col)
            map_grid.addWidget(inp, row, col + 1)
        ex.addLayout(map_grid)

        map_btns = QHBoxLayout()
        self._detect_headers_btn = QPushButton("Inspect Worksheet Headers")
        self._reset_mapping_btn = QPushButton("Reset Default Column Names")
        self._excel_diag_label = QLabel("")
        self._excel_diag_label.setObjectName("PageSubtitle")
        self._excel_diag_label.setWordWrap(True)
        map_btns.addWidget(self._detect_headers_btn)
        map_btns.addWidget(self._reset_mapping_btn)
        map_btns.addWidget(self._excel_diag_label, stretch=1)
        ex.addLayout(map_btns)
        root.addWidget(excel_card)

        # eCCOUNT ERP CONFIGURATION CARD
        erp_card = QFrame()
        erp_card.setObjectName("Card")
        er = QVBoxLayout(erp_card)
        er.setContentsMargins(16, 14, 16, 14)
        er.setSpacing(12)

        erp_hdr = QHBoxLayout()
        erp_title = QLabel("eCCOUNT ERP Integration (Local Office Server • Read-Only)")
        erp_title.setObjectName("SectionTitle")
        self._erp_test_btn = QPushButton("Test ERP Connection")
        self._mock_test_btn = QPushButton("Test Mock ERP")
        erp_hdr.addWidget(erp_title)
        erp_hdr.addStretch(1)
        erp_hdr.addWidget(self._mock_test_btn)
        erp_hdr.addWidget(self._erp_test_btn)
        er.addLayout(erp_hdr)

        erp_note = QLabel(
            "Configure eCCOUNT server URL, endpoints, authentication, and JSON field mappings once confirmed. "
            "Excel Mode works completely offline without ERP."
        )
        erp_note.setObjectName("PageSubtitle")
        erp_note.setWordWrap(True)
        er.addWidget(erp_note)

        form = QFormLayout()
        form.setSpacing(8)
        self._erp_url_input = QLineEdit()
        self._erp_url_input.setPlaceholderText("e.g. http://192.168.1.50:8080 (when confirmed)")
        self._erp_health_input = QLineEdit()
        self._erp_health_input.setPlaceholderText("Health / Ping endpoint path (unconfigured until confirmed)")
        self._erp_lookup_input = QLineEdit()
        self._erp_lookup_input.setPlaceholderText("Plan lookup endpoint path, e.g. /api/.../{plan_no}")

        self._erp_auth_combo = QComboBox()
        self._erp_auth_combo.addItem("None", ERPAuthType.NONE.value)
        self._erp_auth_combo.addItem("API Key Header", ERPAuthType.API_KEY.value)
        self._erp_auth_combo.addItem("Bearer Token", ERPAuthType.BEARER_TOKEN.value)
        self._erp_auth_combo.addItem("Basic Auth (Username / Password)", ERPAuthType.BASIC.value)

        self._erp_header_input = QLineEdit()
        self._erp_token_input = QLineEdit()
        self._erp_token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._erp_user_input = QLineEdit()
        self._erp_pass_input = QLineEdit()
        self._erp_pass_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._erp_timeout_spin = QDoubleSpinBox()
        self._erp_timeout_spin.setRange(1.0, 60.0)
        self._erp_timeout_spin.setSuffix(" sec")
        self._erp_ssl_chk = QCheckBox("Verify TLS/SSL certificates")

        form.addRow("Server URL:", self._erp_url_input)
        form.addRow("Health Endpoint:", self._erp_health_input)
        form.addRow("Plan Lookup Endpoint:", self._erp_lookup_input)
        form.addRow("Authentication:", self._erp_auth_combo)
        form.addRow("API Key Header:", self._erp_header_input)
        form.addRow("API Key / Token:", self._erp_token_input)
        form.addRow("Username:", self._erp_user_input)
        form.addRow("Password:", self._erp_pass_input)
        form.addRow("Timeout:", self._erp_timeout_spin)
        form.addRow("", self._erp_ssl_chk)
        er.addLayout(form)

        # JSON response field mapping
        erp_map_lbl = QLabel("eCCOUNT JSON Field Mapping (supports nested dot-paths like data.product_name):")
        erp_map_lbl.setObjectName("FieldLabel")
        er.addWidget(erp_map_lbl)

        erp_grid = QGridLayout()
        erp_grid.setSpacing(8)
        erp_map_keys = [
            ("plan_no_field", "Plan No. Key"),
            ("product_name_field", "Product Name Key"),
            ("sticker_code_field", "Sticker Code Key"),
            ("line_1_field", "Line 1 Key"),
            ("line_2_field", "Line 2 Key"),
            ("line_3_field", "Line 3 Key"),
            ("line_4_field", "Line 4 Key"),
            ("line_5_field", "Line 5 Key"),
            ("line_6_field", "Line 6 Key"),
        ]
        for idx, (attr, label) in enumerate(erp_map_keys):
            r = idx // 3
            c = (idx % 3) * 2
            lbl = QLabel(f"{label}:")
            lbl.setObjectName("FieldLabel")
            inp = QLineEdit()
            self._erp_field_inputs[attr] = inp
            erp_grid.addWidget(lbl, r, c)
            erp_grid.addWidget(inp, r, c + 1)
        er.addLayout(erp_grid)

        self._erp_diag_label = QLabel("")
        self._erp_diag_label.setObjectName("PageSubtitle")
        self._erp_diag_label.setWordWrap(True)
        er.addWidget(self._erp_diag_label)
        root.addWidget(erp_card)

        root.addStretch(1)
        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # Wire events
        self._browse_wb_btn.clicked.connect(self._browse_workbook)
        self._excel_test_btn.clicked.connect(self._test_excel)
        self._excel_dup_btn.clicked.connect(self._scan_duplicates)
        self._detect_headers_btn.clicked.connect(self._inspect_headers)
        self._reset_mapping_btn.clicked.connect(self._reset_column_mapping)
        self._erp_test_btn.clicked.connect(self._test_erp)
        self._mock_test_btn.clicked.connect(self._test_mock_erp)

    def _load_from_settings(self) -> None:
        s = self._ctrl.settings
        idx = self._mode_combo.findData(s.active_data_source.value)
        if idx >= 0:
            self._mode_combo.setCurrentIndex(idx)

        self._wb_path_input.setText(s.excel.workbook_path)
        self._has_header_chk.setChecked(s.excel.has_header_row)
        self._populate_sheets_if_valid(s.excel.workbook_path, s.excel.worksheet_name)
        for field, inp in self._col_inputs.items():
            inp.setText(s.excel.column_mapping.get(field, DEFAULT_COLUMN_HEADERS[field]))

        self._erp_url_input.setText(s.erp.server_url)
        self._erp_health_input.setText(s.erp.health_endpoint)
        self._erp_lookup_input.setText(s.erp.lookup_endpoint)
        a_idx = self._erp_auth_combo.findData(s.erp.auth_type.value)
        if a_idx >= 0:
            self._erp_auth_combo.setCurrentIndex(a_idx)
        self._erp_header_input.setText(s.erp.api_key_header)
        self._erp_token_input.setText(s.erp.api_key_or_token)
        self._erp_user_input.setText(s.erp.username)
        self._erp_pass_input.setText(s.erp.password)
        self._erp_timeout_spin.setValue(s.erp.timeout_seconds)
        self._erp_ssl_chk.setChecked(s.erp.verify_ssl)

        fm = s.erp.field_mapping
        for attr, inp in self._erp_field_inputs.items():
            inp.setText(str(getattr(fm, attr, "")))

    def _collect_settings_copy(self):
        s = self._ctrl.settings.model_copy(deep=True)
        s.active_data_source = DataSourceMode(self._mode_combo.currentData())
        s.excel.workbook_path = self._wb_path_input.text().strip()
        s.excel.worksheet_name = self._sheet_combo.currentText().strip()
        s.excel.has_header_row = self._has_header_chk.isChecked()
        s.excel.column_mapping = {
            field: (inp.text().strip() or DEFAULT_COLUMN_HEADERS[field])
            for field, inp in self._col_inputs.items()
        }

        s.erp.server_url = self._erp_url_input.text().strip()
        s.erp.health_endpoint = self._erp_health_input.text().strip()
        s.erp.lookup_endpoint = self._erp_lookup_input.text().strip()
        s.erp.auth_type = ERPAuthType(self._erp_auth_combo.currentData())
        s.erp.api_key_header = self._erp_header_input.text().strip() or "X-API-Key"
        s.erp.api_key_or_token = self._erp_token_input.text()
        s.erp.username = self._erp_user_input.text().strip()
        s.erp.password = self._erp_pass_input.text()
        s.erp.timeout_seconds = float(self._erp_timeout_spin.value())
        s.erp.verify_ssl = self._erp_ssl_chk.isChecked()
        for attr, inp in self._erp_field_inputs.items():
            setattr(s.erp.field_mapping, attr, inp.text().strip() or attr.replace("_field", ""))
        return s

    def _browse_workbook(self) -> None:
        start_dir = str(Path(self._wb_path_input.text()).parent) if self._wb_path_input.text() else ""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Product Excel Workbook",
            start_dir,
            "Excel Files (*.xlsx *.xlsm);;All Files (*)",
        )
        if not file_path:
            return
        self._wb_path_input.setText(file_path)
        self._populate_sheets_if_valid(file_path, "")

    def _populate_sheets_if_valid(self, wb_path: str, preferred_sheet: str) -> None:
        self._sheet_combo.clear()
        if not wb_path or not Path(wb_path).is_file():
            if preferred_sheet:
                self._sheet_combo.addItem(preferred_sheet)
            return
        try:
            temp_cfg = self._ctrl.settings.excel.model_copy(
                update={"workbook_path": wb_path, "worksheet_name": preferred_sheet}
            )
            sheets = ExcelDataSource(temp_cfg).list_worksheets()
            self._sheet_combo.addItems(sheets)
            if preferred_sheet and preferred_sheet in sheets:
                self._sheet_combo.setCurrentText(preferred_sheet)
        except SmartLabelError as exc:
            self._excel_diag_label.setText(exc.user_message)

    def _inspect_headers(self) -> None:
        cfg = self._collect_settings_copy().excel
        try:
            headers = ExcelDataSource(cfg).inspect_headers()
            self._excel_diag_label.setText("Detected headers: " + " | ".join(headers))
        except SmartLabelError as exc:
            QMessageBox.warning(self, "Inspect Headers", exc.user_message)

    def _reset_column_mapping(self) -> None:
        for field, inp in self._col_inputs.items():
            inp.setText(DEFAULT_COLUMN_HEADERS[field])

    def _test_excel(self) -> None:
        cfg = self._collect_settings_copy().excel
        res = ExcelDataSource(cfg).test_connection()
        self._excel_diag_label.setText(res.message + (" • " + " | ".join(res.details) if res.details else ""))
        self._active_status_badge.set_status("Excel OK" if res.ok else "Excel Issue", "success" if res.ok else "error")

    def _scan_duplicates(self) -> None:
        cfg = self._collect_settings_copy().excel
        try:
            dups = ExcelDataSource(cfg).scan_duplicate_plans()
            if not dups:
                QMessageBox.information(self, "Duplicate Scan", "No duplicate Plan Numbers found in worksheet.")
            else:
                lines = [f"• Plan '{k}' appears on rows: {', '.join(map(str, v))}" for k, v in list(dups.items())[:25]]
                QMessageBox.warning(
                    self,
                    "Duplicate Plan Numbers Detected",
                    f"Found {len(dups)} duplicate Plan No.(s):\n\n" + "\n".join(lines),
                )
        except SmartLabelError as exc:
            QMessageBox.warning(self, "Duplicate Scan Failed", exc.user_message)

    def _test_erp(self) -> None:
        cfg = self._collect_settings_copy().erp
        res = ERPDataSource(cfg).test_connection()
        self._erp_diag_label.setText(res.message + (" • " + " | ".join(res.details) if res.details else ""))
        self._active_status_badge.set_status("ERP OK" if res.ok else "ERP Offline", "success" if res.ok else "warning")

    def _test_mock_erp(self) -> None:
        res = MockERPDataSource().test_connection()
        self._erp_diag_label.setText(res.message + (" • " + " | ".join(res.details) if res.details else ""))
        self._active_status_badge.set_status("Mock ERP OK", "success")

    def _save_all_and_activate(self) -> None:
        new_settings = self._collect_settings_copy()
        self._ctrl.save_settings(new_settings)
        res = self._ctrl.product_service.test_connection()
        self._active_status_badge.set_status(
            "Connected" if res.ok else "Check Config",
            "success" if res.ok else "warning",
        )
        QMessageBox.information(
            self,
            "Data Source Saved",
            f"Active mode: {self._ctrl.data_source.source_name}\n\n{res.message}",
        )
