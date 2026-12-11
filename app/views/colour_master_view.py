"""Editable Sticker Colour Master management view."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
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
from models.colour import ColourMapping


class ColourMasterView(QWidget):
    """Manage Sticker Code to Header Colour mappings (Add, Edit, Delete)."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_table()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Important hardware honesty note
        note_card = QFrame()
        note_card.setObjectName("SubCard")
        nl = QHBoxLayout(note_card)
        nl.setContentsMargins(14, 10, 14, 10)
        note = QLabel(
            "IMPORTANT: Standard TSC thermal printers print monochrome (black/white). "
            "Colour Master controls the coloured header preview so operators can match pre-coloured "
            "label stock rolls or compatible colour hardware."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #334155; font-weight: 600; background: transparent;")
        nl.addWidget(note)
        root.addWidget(note_card)

        # Editor card
        edit_card = QFrame()
        edit_card.setObjectName("Card")
        ec = QHBoxLayout(edit_card)
        ec.setContentsMargins(16, 14, 16, 14)
        ec.setSpacing(10)

        self._code_input = QLineEdit()
        self._code_input.setPlaceholderText("Code (e.g. 01)")
        self._code_input.setMaximumWidth(120)

        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("Colour Name (e.g. Red)")

        self._hex_input = QLineEdit()
        self._hex_input.setPlaceholderText("#RRGGBB")
        self._hex_input.setMaximumWidth(120)
        self._hex_input.textChanged.connect(self._update_swatch_preview)

        self._swatch_btn = QPushButton("Pick Colour")
        self._swatch_btn.clicked.connect(self._pick_colour)

        self._swatch_preview = QFrame()
        self._swatch_preview.setFixedSize(30, 30)
        self._swatch_preview.setStyleSheet(
            "background-color: #D92D35; border: 1px solid #64748B; border-radius: 6px;"
        )

        self._active_chk = QCheckBox("Active")
        self._active_chk.setChecked(True)

        self._save_btn = QPushButton("Add / Update Mapping")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._save_mapping)

        self._delete_btn = QPushButton("Delete Selected")
        self._delete_btn.setObjectName("DangerButton")
        self._delete_btn.clicked.connect(self._delete_selected)

        ec.addWidget(QLabel("Sticker Code:"))
        ec.addWidget(self._code_input)
        ec.addWidget(QLabel("Colour Name:"))
        ec.addWidget(self._name_input, stretch=1)
        ec.addWidget(QLabel("Hex:"))
        ec.addWidget(self._hex_input)
        ec.addWidget(self._swatch_preview)
        ec.addWidget(self._swatch_btn)
        ec.addWidget(self._active_chk)
        ec.addWidget(self._save_btn)
        ec.addWidget(self._delete_btn)
        root.addWidget(edit_card)

        # Table card
        table_card = QFrame()
        table_card.setObjectName("Card")
        tc = QVBoxLayout(table_card)
        tc.setContentsMargins(16, 14, 16, 14)
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            ["Sticker Code", "Colour Name", "Hex Code", "Preview Swatch", "Active"]
        )
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.itemSelectionChanged.connect(self._on_row_selected)
        tc.addWidget(self._table)
        root.addWidget(table_card, stretch=1)

    def _update_swatch_preview(self) -> None:
        text = self._hex_input.text().strip()
        if not text.startswith("#"):
            text = f"#{text}"
        if QColor(text).isValid():
            self._swatch_preview.setStyleSheet(
                f"background-color: {text}; border: 1px solid #64748B; border-radius: 6px;"
            )

    def _pick_colour(self) -> None:
        current = QColor(self._hex_input.text().strip() or "#D92D35")
        chosen = QColorDialog.getColor(current, self, "Select Header Colour")
        if chosen.isValid():
            self._hex_input.setText(chosen.name().upper())

    def _load_table(self) -> None:
        mappings = self._ctrl.colour_service.list_colours(active_only=False)
        self._table.setRowCount(len(mappings))
        for row, m in enumerate(mappings):
            self._table.setItem(row, 0, QTableWidgetItem(m.sticker_code))
            self._table.setItem(row, 1, QTableWidgetItem(m.colour_name))
            self._table.setItem(row, 2, QTableWidgetItem(m.hex_code))

            swatch_item = QTableWidgetItem(f"  {m.colour_name}")
            swatch_item.setBackground(QColor(m.hex_code))
            swatch_item.setForeground(QColor(m.contrast_text_hex))
            self._table.setItem(row, 3, swatch_item)

            active_item = QTableWidgetItem("Yes" if m.is_active else "No")
            active_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(row, 4, active_item)

    def _on_row_selected(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return
        r = rows[0].row()
        self._code_input.setText(self._table.item(r, 0).text())
        self._name_input.setText(self._table.item(r, 1).text())
        self._hex_input.setText(self._table.item(r, 2).text())
        self._active_chk.setChecked(self._table.item(r, 4).text() == "Yes")

    def _save_mapping(self) -> None:
        try:
            mapping = ColourMapping(
                sticker_code=self._code_input.text(),
                colour_name=self._name_input.text(),
                hex_code=self._hex_input.text(),
                is_active=self._active_chk.isChecked(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Invalid Colour Mapping", str(exc))
            return

        self._ctrl.colour_service.upsert_colour(mapping)
        self._load_table()
        self._ctrl.notify_colours_changed()

    def _delete_selected(self) -> None:
        code = self._code_input.text().strip()
        if not code:
            QMessageBox.information(self, "Delete Mapping", "Select a Sticker Code row first.")
            return
        confirm = QMessageBox.question(
            self,
            "Delete Colour Mapping",
            f"Delete Sticker Code '{code}' from Colour Master?",
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self._ctrl.colour_service.delete_colour(code)
        self._load_table()
        self._ctrl.notify_colours_changed()
