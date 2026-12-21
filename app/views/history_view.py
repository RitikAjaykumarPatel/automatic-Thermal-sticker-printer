"""SQLite Print History view with search, status filtering, and confirmed reprint."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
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
from models.print_job import PrintHistoryEntry, PrintStatus


class PrintHistoryView(QWidget):
    """Searchable history of print jobs including migrated legacy records."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._entries: list[PrintHistoryEntry] = []
        self._build_ui()
        self._ctrl.history_updated.connect(self.refresh_table)
        self.refresh_table()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        bar_card = QFrame()
        bar_card.setObjectName("Card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(16, 12, 16, 12)
        bar.setSpacing(10)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Search Item No., Product Name, Barcode No., or Printer...")
        self._search_input.textChanged.connect(self.refresh_table)

        self._status_combo = QComboBox()
        self._status_combo.setMinimumWidth(145)
        self._status_combo.addItem("All Statuses", None)
        self._status_combo.addItem("SUCCESS", PrintStatus.SUCCESS)
        self._status_combo.addItem("FAILED", PrintStatus.FAILED)
        self._status_combo.addItem("CANCELLED", PrintStatus.CANCELLED)
        self._status_combo.currentIndexChanged.connect(self.refresh_table)

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.clicked.connect(self.refresh_table)

        self._reprint_btn = QPushButton("Confirmed Reprint...")
        self._reprint_btn.setObjectName("PrimaryButton")
        self._reprint_btn.clicked.connect(self._on_reprint_clicked)

        status_lbl = QLabel("STATUS:")
        status_lbl.setObjectName("FieldLabel")
        bar.addWidget(self._search_input, stretch=1)
        bar.addWidget(status_lbl)
        bar.addWidget(self._status_combo)
        bar.addWidget(self._refresh_btn)
        bar.addWidget(self._reprint_btn)
        root.addWidget(bar_card)

        table_card = QFrame()
        table_card.setObjectName("Card")
        tc = QVBoxLayout(table_card)
        tc.setContentsMargins(16, 14, 16, 14)

        self._table = QTableWidget(0, 9)
        self._table.setHorizontalHeaderLabels(
            [
                "Date & Time",
                "Item No.",
                "Product Name",
                "Barcode No.",
                "Qty",
                "Printer",
                "Source",
                "Status",
                "Error / Details",
            ]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(34)
        tc.addWidget(self._table)
        root.addWidget(table_card, stretch=1)

    def refresh_table(self) -> None:
        status_val = self._status_combo.currentData()
        self._entries = self._ctrl.history_service.query_history(
            search_text=self._search_input.text(),
            status_filter=status_val,
        )
        self._table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            self._table.setItem(row, 0, QTableWidgetItem(entry.printed_at.strftime("%Y-%m-%d %H:%M:%S")))
            item_label = entry.item_no
            if entry.legacy_plan_no and entry.legacy_plan_no != entry.item_no:
                item_label += f" (legacy: {entry.legacy_plan_no})"
            self._table.setItem(row, 1, QTableWidgetItem(item_label))
            self._table.setItem(row, 2, QTableWidgetItem(entry.product_name))
            self._table.setItem(row, 3, QTableWidgetItem(entry.barcode_no or "—"))

            qty_item = QTableWidgetItem(str(entry.quantity))
            qty_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 4, qty_item)

            self._table.setItem(row, 5, QTableWidgetItem(entry.printer_name))
            self._table.setItem(row, 6, QTableWidgetItem(entry.data_source))

            status_item = QTableWidgetItem(entry.status.value)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if entry.status == PrintStatus.SUCCESS:
                status_item.setBackground(QColor("#DCFCE7"))
                status_item.setForeground(QColor("#14532D"))
            elif entry.status == PrintStatus.FAILED:
                status_item.setBackground(QColor("#FFDAD6"))
                status_item.setForeground(QColor("#93000A"))
            else:
                status_item.setBackground(QColor("#FEF3C7"))
                status_item.setForeground(QColor("#78350F"))
            self._table.setItem(row, 7, status_item)

            details = entry.error_details or ""
            if entry.legacy_plan_no and not details:
                details = "Migrated from v1 history"
            self._table.setItem(row, 8, QTableWidgetItem(details))

        self._table.resizeColumnsToContents()

    def _on_reprint_clicked(self) -> None:
        selected = self._table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "Confirmed Reprint", "Select a print history row first.")
            return
        entry = self._entries[selected[0].row()]
        warning_prefix = (
            "NOTE: This previous job FAILED and is never reprinted automatically.\n\n"
            if entry.status == PrintStatus.FAILED
            else ""
        )
        confirm = QMessageBox.question(
            self,
            "Confirm Reprint Load",
            f"{warning_prefix}"
            f"Load Item No. '{entry.item_no}' ({entry.product_name}) with quantity {entry.quantity} "
            "into Print Stickers to verify preview and print?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        main_win = self.window()
        if hasattr(main_win, "open_dashboard_for_reprint"):
            main_win.open_dashboard_for_reprint(entry.item_no, entry.quantity)  # type: ignore[attr-defined]
