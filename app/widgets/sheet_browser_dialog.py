"""Searchable dialog to browse and select rows from the connected Excel/data source."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from models.exceptions import SmartLabelError
from models.product import ProductRecord
from models.settings import DataSourceMode


class ConnectedSheetDialog(QDialog):
    """Browse connected Excel / data-source rows alongside SmartLabel."""

    plan_selected = Signal(str)

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._records: list[ProductRecord] = []
        self.setWindowTitle("Connected Database — Browse Products")
        self.resize(860, 520)
        self._build_ui()
        self._ctrl.workbook_synced.connect(self._on_external_sync)
        self.refresh_rows()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter by Plan No., Product Name, Sticker Code, or Line text...")
        self._search_input.textChanged.connect(self._apply_filter)

        self._refresh_btn = QPushButton("Sync Now")
        self._refresh_btn.clicked.connect(self.refresh_rows)

        self._open_excel_btn = QPushButton("Open in Excel")
        self._open_excel_btn.clicked.connect(self._open_excel)
        self._open_excel_btn.setVisible(
            self._ctrl.settings.active_data_source == DataSourceMode.EXCEL
        )

        top.addWidget(self._search_input, stretch=1)
        top.addWidget(self._refresh_btn)
        top.addWidget(self._open_excel_btn)
        root.addLayout(top)

        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("PageSubtitle")
        root.addWidget(self._status_lbl)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            ["Row", "Plan No.", "Product Name", "Code", "Sticker Lines"]
        )
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self._table.setColumnWidth(2, 200)
        self._table.doubleClicked.connect(self._select_current_row)
        root.addWidget(self._table, stretch=1)

        bottom = QHBoxLayout()
        hint = QLabel("Tip: Keep Excel open side-by-side. Changes saved in Excel auto-sync here.")
        hint.setObjectName("PageSubtitle")
        self._load_btn = QPushButton("Load Selected Plan")
        self._load_btn.setObjectName("PrimaryButton")
        self._load_btn.clicked.connect(self._select_current_row)
        self._close_btn = QPushButton("Close")
        self._close_btn.clicked.connect(self.close)
        bottom.addWidget(hint, stretch=1)
        bottom.addWidget(self._close_btn)
        bottom.addWidget(self._load_btn)
        root.addLayout(bottom)

    def _on_external_sync(self, _stamp: str) -> None:
        if self.isVisible():
            self.refresh_rows()

    def refresh_rows(self) -> None:
        try:
            self._records = self._ctrl.product_service.list_products(limit=1000)
            self._status_lbl.setText(
                f"Source: {self._ctrl.data_source.source_name} • Loaded {len(self._records)} product row(s)"
            )
        except SmartLabelError as exc:
            self._records = []
            self._status_lbl.setText(exc.user_message)
        except Exception as exc:
            self._records = []
            self._status_lbl.setText(f"Could not read data source: {exc}")
        self._apply_filter()

    def _apply_filter(self) -> None:
        needle = self._search_input.text().strip().lower()
        filtered = [
            rec
            for rec in self._records
            if not needle
            or needle in rec.plan_no.lower()
            or needle in rec.product_name.lower()
            or needle in rec.sticker_code.lower()
            or any(needle in line.text.lower() for line in rec.populated_lines)
        ]

        self._table.setRowCount(len(filtered))
        for r_idx, rec in enumerate(filtered):
            row_item = QTableWidgetItem(str(rec.row_number) if rec.row_number else "—")
            row_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            plan_item = QTableWidgetItem(rec.plan_no)
            plan_item.setData(Qt.ItemDataRole.UserRole, rec.plan_no)
            name_item = QTableWidgetItem(rec.product_name)
            code_item = QTableWidgetItem(rec.sticker_code)
            code_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            lines_text = " | ".join(line.text for line in rec.populated_lines)
            lines_item = QTableWidgetItem(lines_text)

            self._table.setItem(r_idx, 0, row_item)
            self._table.setItem(r_idx, 1, plan_item)
            self._table.setItem(r_idx, 2, name_item)
            self._table.setItem(r_idx, 3, code_item)
            self._table.setItem(r_idx, 4, lines_item)

        if filtered:
            self._table.selectRow(0)

    def _select_current_row(self) -> None:
        selected = self._table.selectedItems()
        if not selected:
            return
        row_idx = selected[0].row()
        plan_item = self._table.item(row_idx, 1)
        if plan_item is None:
            return
        plan_no = str(plan_item.data(Qt.ItemDataRole.UserRole) or plan_item.text()).strip()
        if plan_no:
            self.plan_selected.emit(plan_no)
            self.accept()

    def _open_excel(self) -> None:
        try:
            self._ctrl.open_connected_workbook()
        except Exception as exc:
            QMessageBox.warning(self, "Open Excel Failed", str(exc))
