"""Administrator Excel & Data Management view (two-sheet validation report)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from config.constants import (
    BARCODE_LOGICAL_FIELDS,
    DEFAULT_BARCODE_HEADERS,
    DEFAULT_BARCODE_SHEET,
    DEFAULT_PRODUCT_HEADERS,
    DEFAULT_PRODUCT_SHEET,
    PRODUCT_LOGICAL_FIELDS,
)
from data_sources.excel_source import ExcelDataSource
from models.exceptions import SmartLabelError
from models.product import ExcelValidationReport, ValidationSeverity


class DataSourceView(QWidget):
    """External Excel editing workflow + Product Master & Barcode Master validation."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._prod_col_inputs: dict[str, QLineEdit] = {}
        self._bc_col_inputs: dict[str, QLineEdit] = {}
        self._build_ui()
        self._load_from_settings()
        if self._ctrl.last_validation_report is not None:
            self._render_report(self._ctrl.last_validation_report)

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setObjectName("TransparentContainer")
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(16)

        # Current Excel Workbook card (matches SmartLabel Industrial mockup)
        wb_card = QFrame()
        wb_card.setObjectName("Card")
        wc = QVBoxLayout(wb_card)
        wc.setContentsMargins(18, 16, 18, 16)
        wc.setSpacing(14)

        hdr = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        t = QLabel("Current Excel Workbook")
        t.setObjectName("SectionTitle")
        sub = QLabel(
            "Read-only connection. Edit and save in Microsoft Excel externally, then click Reload Excel Data."
        )
        sub.setObjectName("PageSubtitle")
        title_box.addWidget(t)
        title_box.addWidget(sub)
        self._status_badge = StatusBadge("Not Loaded", "neutral")
        hdr.addLayout(title_box)
        hdr.addStretch(1)
        hdr.addWidget(self._status_badge)
        wc.addLayout(hdr)

        # Summary inset panel
        summary_box = QFrame()
        summary_box.setObjectName("SubCard")
        sg = QGridLayout(summary_box)
        sg.setContentsMargins(16, 12, 16, 12)
        sg.setHorizontalSpacing(24)
        sg.setVerticalSpacing(4)

        sg.addWidget(self._field_lbl("WORKBOOK FILE"), 0, 0)
        sg.addWidget(self._field_lbl("PRODUCT / BARCODE SHEETS"), 0, 1)
        sg.addWidget(self._field_lbl("LAST SUCCESSFUL RELOAD"), 0, 2)
        sg.addWidget(self._field_lbl("BARCODE MATCHING"), 0, 3)

        self._lbl_wb_name = QLabel("None selected")
        self._lbl_wb_name.setObjectName("MonoValue")
        self._lbl_sheets = QLabel("—")
        self._lbl_sheets.setObjectName("MonoValue")
        self._lbl_reload_time = QLabel("Never")
        self._lbl_reload_time.setObjectName("MonoValue")
        self._lbl_match_stats = QLabel("—")
        self._lbl_match_stats.setObjectName("MonoValue")
        sg.addWidget(self._lbl_wb_name, 1, 0)
        sg.addWidget(self._lbl_sheets, 1, 1)
        sg.addWidget(self._lbl_reload_time, 1, 2)
        sg.addWidget(self._lbl_match_stats, 1, 3)
        wc.addWidget(summary_box)

        # Action button strip
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self._reload_btn = QPushButton("Reload Excel Data")
        self._reload_btn.setObjectName("PrimaryButton")
        self._open_btn = QPushButton("Open Excel File")
        self._browse_btn = QPushButton("Change Workbook...")
        self._save_btn = QPushButton("Save Mapping && Reload")
        btn_row.addWidget(self._reload_btn)
        btn_row.addWidget(self._open_btn)
        btn_row.addWidget(self._browse_btn)
        btn_row.addWidget(self._save_btn)
        btn_row.addStretch(1)
        wc.addLayout(btn_row)
        root.addWidget(wb_card)

        # Workbook path & worksheet selectors + column mappings
        map_card = QFrame()
        map_card.setObjectName("Card")
        mc = QVBoxLayout(map_card)
        mc.setContentsMargins(18, 16, 18, 16)
        mc.setSpacing(12)

        mhdr = QHBoxLayout()
        mt = QLabel("Worksheet & Column Mapping")
        mt.setObjectName("SectionTitle")
        self._reset_btn = QPushButton("Reset Defaults")
        mhdr.addWidget(mt)
        mhdr.addStretch(1)
        mhdr.addWidget(self._reset_btn)
        mc.addLayout(mhdr)

        path_row = QHBoxLayout()
        path_row.setSpacing(10)
        self._wb_path_input = QLineEdit()
        self._wb_path_input.setPlaceholderText("Select an .xlsx or .xlsm workbook...")
        self._prod_sheet_combo = QComboBox()
        self._prod_sheet_combo.setMinimumWidth(175)
        self._prod_sheet_combo.setEditable(True)
        self._bc_sheet_combo = QComboBox()
        self._bc_sheet_combo.setMinimumWidth(175)
        self._bc_sheet_combo.setEditable(True)
        path_row.addWidget(self._field_lbl("PATH:"))
        path_row.addWidget(self._wb_path_input, stretch=1)
        path_row.addWidget(self._field_lbl("PRODUCT SHEET:"))
        path_row.addWidget(self._prod_sheet_combo)
        path_row.addWidget(self._field_lbl("BARCODE SHEET:"))
        path_row.addWidget(self._bc_sheet_combo)
        mc.addLayout(path_row)

        opts_row = QHBoxLayout()
        self._has_header_chk = QCheckBox("First row contains column headers")
        self._has_header_chk.setChecked(True)
        self._unique_bc_chk = QCheckBox("Require unique Barcode No. per product")
        self._unique_bc_chk.setChecked(True)
        opts_row.addWidget(self._has_header_chk)
        opts_row.addWidget(self._unique_bc_chk)
        opts_row.addStretch(1)
        mc.addLayout(opts_row)

        # Product Master columns
        mc.addWidget(self._field_lbl("PRODUCT MASTER COLUMNS"))
        pm_grid = QGridLayout()
        pm_grid.setHorizontalSpacing(10)
        pm_grid.setVerticalSpacing(10)
        for idx, field in enumerate(PRODUCT_LOGICAL_FIELDS):
            r = idx // 3
            c = (idx % 3) * 2
            lbl = QLabel(f"{DEFAULT_PRODUCT_HEADERS[field]}:")
            lbl.setObjectName("FieldLabel")
            inp = QLineEdit()
            inp.setPlaceholderText(DEFAULT_PRODUCT_HEADERS[field])
            self._prod_col_inputs[field] = inp
            pm_grid.addWidget(lbl, r, c)
            pm_grid.addWidget(inp, r, c + 1)
        mc.addLayout(pm_grid)

        # Barcode Master columns
        mc.addWidget(self._field_lbl("BARCODE MASTER COLUMNS (AUTHORITATIVE SOURCE)"))
        bc_grid = QGridLayout()
        bc_grid.setHorizontalSpacing(10)
        bc_grid.setVerticalSpacing(10)
        for idx, field in enumerate(BARCODE_LOGICAL_FIELDS):
            lbl = QLabel(f"{DEFAULT_BARCODE_HEADERS[field]}:")
            lbl.setObjectName("FieldLabel")
            inp = QLineEdit()
            inp.setPlaceholderText(DEFAULT_BARCODE_HEADERS[field])
            self._bc_col_inputs[field] = inp
            bc_grid.addWidget(lbl, 0, idx * 2)
            bc_grid.addWidget(inp, 0, idx * 2 + 1)
        mc.addLayout(bc_grid)
        root.addWidget(map_card)

        # Validation Report card
        val_card = QFrame()
        val_card.setObjectName("Card")
        vc = QVBoxLayout(val_card)
        vc.setContentsMargins(18, 16, 18, 16)
        vc.setSpacing(10)

        vhdr = QHBoxLayout()
        vt = QLabel("Workbook Validation Report")
        vt.setObjectName("SectionTitle")
        self._val_summary_badge = StatusBadge("No Report", "neutral")
        vhdr.addWidget(vt)
        vhdr.addStretch(1)
        vhdr.addWidget(self._val_summary_badge)
        vc.addLayout(vhdr)

        self._val_table = QTableWidget(0, 5)
        self._val_table.setHorizontalHeaderLabels(["Severity", "Sheet", "Item No.", "Row", "Details"])
        self._val_table.setMinimumHeight(210)
        self._val_table.setAlternatingRowColors(True)
        self._val_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._val_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._val_table.verticalHeader().setVisible(False)
        self._val_table.verticalHeader().setDefaultSectionSize(32)
        vh = self._val_table.horizontalHeader()
        vh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        vh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        vh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        vh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        vh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        vc.addWidget(self._val_table)
        root.addWidget(val_card)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self._browse_btn.clicked.connect(self._browse_workbook)
        self._open_btn.clicked.connect(self._open_excel)
        self._reload_btn.clicked.connect(self._reload_excel)
        self._save_btn.clicked.connect(self._save_and_reload)
        self._reset_btn.clicked.connect(self._reset_defaults)

    @staticmethod
    def _field_lbl(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def _load_from_settings(self) -> None:
        ex = self._ctrl.settings.excel
        self._wb_path_input.setText(ex.workbook_path)
        self._lbl_wb_name.setText(Path(ex.workbook_path).name if ex.workbook_path else "None selected")
        self._lbl_reload_time.setText(ex.last_successful_reload or "Never")
        self._has_header_chk.setChecked(ex.has_header_row)
        self._unique_bc_chk.setChecked(ex.enforce_unique_barcodes)
        self._populate_sheets(ex.workbook_path, ex.product_sheet_name, ex.barcode_sheet_name)
        for field, inp in self._prod_col_inputs.items():
            inp.setText(ex.product_column_mapping.get(field, DEFAULT_PRODUCT_HEADERS[field]))
        for field, inp in self._bc_col_inputs.items():
            inp.setText(ex.barcode_column_mapping.get(field, DEFAULT_BARCODE_HEADERS[field]))

    def _populate_sheets(self, wb_path: str, prod_pref: str, bc_pref: str) -> None:
        self._prod_sheet_combo.clear()
        self._bc_sheet_combo.clear()
        sheets: list[str] = []
        if wb_path and Path(wb_path).is_file():
            try:
                tmp = self._ctrl.settings.excel.model_copy(update={"workbook_path": wb_path})
                sheets = ExcelDataSource(tmp).list_worksheets()
            except SmartLabelError:
                pass
        if sheets:
            self._prod_sheet_combo.addItems(sheets)
            self._bc_sheet_combo.addItems(sheets)
            self._prod_sheet_combo.setCurrentText(
                prod_pref if prod_pref in sheets else (DEFAULT_PRODUCT_SHEET if DEFAULT_PRODUCT_SHEET in sheets else sheets[0])
            )
            self._bc_sheet_combo.setCurrentText(
                bc_pref if bc_pref in sheets else (DEFAULT_BARCODE_SHEET if DEFAULT_BARCODE_SHEET in sheets else "")
            )
        else:
            self._prod_sheet_combo.setCurrentText(prod_pref or DEFAULT_PRODUCT_SHEET)
            self._bc_sheet_combo.setCurrentText(bc_pref or DEFAULT_BARCODE_SHEET)

    def _browse_workbook(self) -> None:
        start_dir = str(Path(self._wb_path_input.text()).parent) if self._wb_path_input.text() else ""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select SmartLabel Excel Workbook",
            start_dir,
            "Excel Files (*.xlsx *.xlsm);;All Files (*)",
        )
        if not file_path:
            return
        self._wb_path_input.setText(file_path)
        self._lbl_wb_name.setText(Path(file_path).name)
        self._populate_sheets(file_path, DEFAULT_PRODUCT_SHEET, DEFAULT_BARCODE_SHEET)

    def _reset_defaults(self) -> None:
        self._prod_sheet_combo.setCurrentText(DEFAULT_PRODUCT_SHEET)
        self._bc_sheet_combo.setCurrentText(DEFAULT_BARCODE_SHEET)
        for field, inp in self._prod_col_inputs.items():
            inp.setText(DEFAULT_PRODUCT_HEADERS[field])
        for field, inp in self._bc_col_inputs.items():
            inp.setText(DEFAULT_BARCODE_HEADERS[field])

    def _collect_settings(self):
        s = self._ctrl.settings.model_copy(deep=True)
        s.excel.workbook_path = self._wb_path_input.text().strip()
        s.excel.product_sheet_name = self._prod_sheet_combo.currentText().strip() or DEFAULT_PRODUCT_SHEET
        s.excel.barcode_sheet_name = self._bc_sheet_combo.currentText().strip() or DEFAULT_BARCODE_SHEET
        s.excel.has_header_row = self._has_header_chk.isChecked()
        s.excel.enforce_unique_barcodes = self._unique_bc_chk.isChecked()
        s.excel.product_column_mapping = {
            f: (inp.text().strip() or DEFAULT_PRODUCT_HEADERS[f])
            for f, inp in self._prod_col_inputs.items()
        }
        s.excel.barcode_column_mapping = {
            f: (inp.text().strip() or DEFAULT_BARCODE_HEADERS[f])
            for f, inp in self._bc_col_inputs.items()
        }
        return s

    def _open_excel(self) -> None:
        try:
            self._ctrl.open_connected_workbook()
        except Exception as exc:
            QMessageBox.warning(self, "Open Excel Failed", str(exc))

    def _save_and_reload(self) -> None:
        try:
            self._ctrl.save_settings(self._collect_settings(), audit_action="Excel Settings Updated")
            self._reload_excel()
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Excel Settings Error", exc.user_message)

    def _reload_excel(self) -> None:
        try:
            report = self._ctrl.reload_excel_data()
            self._render_report(report)
            self._lbl_reload_time.setText(self._ctrl.settings.excel.last_successful_reload or "Just now")
            if not report.ok:
                QMessageBox.warning(self, "Reload Validation Failed", report.error_message or "See validation report.")
        except SmartLabelError as exc:
            if self._ctrl.last_validation_report is not None:
                self._render_report(self._ctrl.last_validation_report)
            else:
                self._status_badge.set_status("Reload Failed", "error")
            QMessageBox.critical(self, "Excel Reload Failed", exc.user_message)

    def _render_report(self, report: ExcelValidationReport) -> None:
        self._lbl_wb_name.setText(report.workbook_name or "None")
        bc_tag = report.barcode_sheet if report.barcode_sheet_found else f"{report.barcode_sheet} (Missing)"
        self._lbl_sheets.setText(f"{report.product_sheet} / {bc_tag}")
        self._lbl_match_stats.setText(f"{report.matched_barcode_count} / {report.product_count} matched")

        if not report.ok:
            self._status_badge.set_status("Failed", "error")
            self._val_summary_badge.set_status(f"{report.error_count} Error(s)", "error")
        elif report.error_count > 0:
            self._status_badge.set_status("Issues Found", "warning")
            self._val_summary_badge.set_status(
                f"{report.error_count} Error(s), {report.warning_count} Warning(s)", "error"
            )
        elif report.warning_count > 0:
            self._status_badge.set_status("Connected", "success")
            self._val_summary_badge.set_status(f"{report.warning_count} Warning(s)", "warning")
        else:
            self._status_badge.set_status("Connected", "success")
            self._val_summary_badge.set_status("All Checks Passed", "success")

        self._val_table.setRowCount(len(report.issues))
        for idx, issue in enumerate(report.issues):
            sev_item = QTableWidgetItem(issue.severity.value.upper())
            if issue.severity == ValidationSeverity.ERROR:
                sev_item.setBackground(QColor("#FFDAD6"))
                sev_item.setForeground(QColor("#93000A"))
            elif issue.severity == ValidationSeverity.WARNING:
                sev_item.setBackground(QColor("#FEF3C7"))
                sev_item.setForeground(QColor("#78350F"))
            else:
                sev_item.setBackground(QColor("#E8EEFF"))
                sev_item.setForeground(QColor("#0037B0"))
            self._val_table.setItem(idx, 0, sev_item)
            self._val_table.setItem(idx, 1, QTableWidgetItem(issue.sheet))
            self._val_table.setItem(idx, 2, QTableWidgetItem(issue.item_no))
            self._val_table.setItem(idx, 3, QTableWidgetItem(str(issue.row_number) if issue.row_number else "—"))
            self._val_table.setItem(idx, 4, QTableWidgetItem(issue.message))
