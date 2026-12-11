"""SQLite Print History view with search, filtering, and confirmed reprinting."""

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
    """Searchable and filterable history of all sticker print operations."""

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

        # Filter bar card
        bar_card = QFrame()
        bar_card.setObjectName("Card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(16, 12, 16, 12)
        bar.setSpacing(10)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Search Plan No., Product Name, Sticker Code, or Printer...")
        self._search_input.textChanged.connect(self.refresh_table)

        self._status_combo = QComboBox()
        self._status_combo.addItem("All Statuses", None)
        self._status_combo.addItem("SUCCESS", PrintStatus.SUCCESS)
        self._status_combo.addItem("FAILED", PrintStatus.FAILED)
        self._status_combo.addItem("CANCELLED", PrintStatus.CANCELLED)
        self._status_combo.currentIndexChanged.connect(self.refresh_table)

        self._source_combo = QComboBox()
        self._source_combo.addItems(["All", "Excel", "eCCOUNT ERP", "Mock ERP (eCCOUNT Simulator)"])
        self._source_combo.currentIndexChanged.connect(self.refresh_table)

        self._reprint_btn = QPushButton("Confirmed Reprint...")
        self._reprint_btn.setObjectName("PrimaryButton")
        self._reprint_btn.clicked.connect(self._on_reprint_clicked)

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.clicked.connect(self.refresh_table)

        bar.addWidget(self._search_input, stretch=1)
        bar.addWidget(QLabel("Status:"))
        bar.addWidget(self._status_combo)
        bar.addWidget(QLabel("Source:"))
        bar.addWidget(self._source_combo)
        bar.addWidget(self._refresh_btn)
        bar.addWidget(self._reprint_btn)
        root.addWidget(bar_card)

        # Table card
        table_card = QFrame()
        table_card.setObjectName("Card")
        tc = QVBoxLayout(table_card)
        tc.setContentsMargins(16, 14, 16, 14)

        self._table = QTableWidget(0, 9)
        self._table.setHorizontalHeaderLabels(
            [
                "Date & Time",
                "Plan No.",
                "Product Name",
                "Code",
                "Qty",
                "Printer",
                "Data Source",
                "Status",
                "Error / Details",
            ]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tc.addWidget(self._table)
        root.addWidget(table_card, stretch=1)

    def refresh_table(self) -> None:
        status_val = self._status_combo.currentData()
        source_val = self._source_combo.currentText()
        self._entries = self._ctrl.history_service.query_history(
            search_text=self._search_input.text(),
            status_filter=status_val,
            source_filter=source_val,
        )
        self._table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            self._table.setItem(row, 0, QTableWidgetItem(entry.printed_at.strftime("%Y-%m-%d %H:%M:%S")))
            self._table.setItem(row, 1, QTableWidgetItem(entry.plan_no))
            self._table.setItem(row, 2, QTableWidgetItem(entry.product_name))
            self._table.setItem(row, 3, QTableWidgetItem(entry.sticker_code))

            qty_item = QTableWidgetItem(str(entry.quantity))
            qty_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 4, qty_item)

            self._table.setItem(row, 5, QTableWidgetItem(entry.printer_name))
            self._table.setItem(row, 6, QTableWidgetItem(entry.data_source))

            status_item = QTableWidgetItem(entry.status.value)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if entry.status == PrintStatus.SUCCESS:
                status_item.setBackground(QColor("#DCFCE7"))
                status_item.setForeground(QColor("#15803D"))
            elif entry.status == PrintStatus.FAILED:
                status_item.setBackground(QColor("#FEE2E2"))
                status_item.setForeground(QColor("#DC2626"))
            else:
                status_item.setBackground(QColor("#FEF3C7"))
                status_item.setForeground(QColor("#B45309"))
            self._table.setItem(row, 7, status_item)

            self._table.setItem(row, 8, QTableWidgetItem(entry.error_details or ""))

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
            f"Load Plan No. '{entry.plan_no}' ({entry.product_name}) with quantity {entry.quantity} "
            "into the Operator Dashboard to verify preview and print?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        # Emit navigation and let MainWindow route Plan No + Quantity into Dashboard
        self.parent_reprint_callback(entry.plan_no, entry.quantity)

    def parent_reprint_callback(self, plan_no: str, quantity: int) -> None:
        # Overridden or connected via MainWindow
        main_win = self.window()
        if hasattr(main_win, "open_dashboard_for_reprint"):
            main_win.open_dashboard_for_reprint(plan_no, quantity)  # type: ignore[attr-defined]
