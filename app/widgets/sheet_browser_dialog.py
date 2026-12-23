"""Searchable dialog to browse and select products from Product Master."""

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
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.animations import animate_dialog_open
from app.state import SmartLabelController
from models.exceptions import SmartLabelError
from models.product import ProductRecord


class ConnectedSheetDialog(QDialog):
    """Browse product records and barcode values from the same worksheet."""

    item_selected = Signal(str)

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._records: list[ProductRecord] = []
        self.setWindowTitle("Browse Product Master")
        self.resize(860, 520)
        self._build_ui()
        self.refresh_rows()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter by Item No., Product Name, Barcode No., or Line text...")
        self._search_input.textChanged.connect(self._apply_filter)
        top.addWidget(self._search_input, stretch=1)
        root.addLayout(top)

        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("PageSubtitle")
        root.addWidget(self._status_lbl)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            ["Row", "Item No.", "Product Name", "Barcode No.", "Sticker Lines"]
        )
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(32)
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
        hint = QLabel("Read-only product worksheet view, including the Barcode No. column.")
        hint.setObjectName("PageSubtitle")
        self._load_btn = QPushButton("Load Selected Item")
        self._load_btn.setObjectName("PrimaryButton")
        self._load_btn.clicked.connect(self._select_current_row)
        self._close_btn = QPushButton("Close")
        self._close_btn.clicked.connect(self.close)
        bottom.addWidget(hint, stretch=1)
        bottom.addWidget(self._close_btn)
        bottom.addWidget(self._load_btn)
        root.addLayout(bottom)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        animate_dialog_open(self)

    def refresh_rows(self) -> None:
        try:
            self._records = self._ctrl.product_service.list_products(limit=1000)
            self._status_lbl.setText(f"Loaded {len(self._records)} product(s) from Excel workbook.")
        except SmartLabelError as exc:
            self._records = []
            self._status_lbl.setText(exc.user_message)
        except Exception as exc:
            self._records = []
            self._status_lbl.setText(f"Could not read Excel workbook: {exc}")
        self._apply_filter()

    def _apply_filter(self) -> None:
        needle = self._search_input.text().strip().lower()
        filtered = [
            rec
            for rec in self._records
            if not needle
            or needle in rec.item_no.lower()
            or needle in rec.product_name.lower()
            or needle in rec.barcode_no.lower()
            or any(needle in line.text.lower() for line in rec.populated_lines)
        ]

        self._table.setRowCount(len(filtered))
        for r_idx, rec in enumerate(filtered):
            row_item = QTableWidgetItem(str(rec.row_number) if rec.row_number else "—")
            row_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_cell = QTableWidgetItem(rec.item_no)
            item_cell.setData(Qt.ItemDataRole.UserRole, rec.item_no)
            name_cell = QTableWidgetItem(rec.product_name)
            bc_cell = QTableWidgetItem(rec.barcode_no or "Missing")
            bc_cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            lines_text = " | ".join(line.text for line in rec.populated_lines)
            lines_item = QTableWidgetItem(lines_text)

            self._table.setItem(r_idx, 0, row_item)
            self._table.setItem(r_idx, 1, item_cell)
            self._table.setItem(r_idx, 2, name_cell)
            self._table.setItem(r_idx, 3, bc_cell)
            self._table.setItem(r_idx, 4, lines_item)

        if filtered:
            self._table.selectRow(0)

    def _select_current_row(self) -> None:
        selected = self._table.selectedItems()
        if not selected:
            return
        row_idx = selected[0].row()
        item_cell = self._table.item(row_idx, 1)
        if item_cell is None:
            return
        item_no = str(item_cell.data(Qt.ItemDataRole.UserRole) or item_cell.text()).strip()
        if item_no:
            self.item_selected.emit(item_no)
            self.accept()
