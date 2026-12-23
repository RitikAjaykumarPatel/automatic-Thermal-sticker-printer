"""Authentication dialogs and multi-match Product Name selector."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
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
from models.product import ProductRecord
from services.auth_service import AuthService, MIN_PASSWORD_LENGTH


class AdminSetupDialog(QDialog):
    """Secure first-time administrator password setup (Argon2id hashed, no default password)."""

    def __init__(self, auth_service: AuthService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._auth = auth_service
        self.setWindowTitle("SmartLabel — First-Time Administrator Setup")
        self.setMinimumWidth(420)
        self.setModal(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)

        title = QLabel("Create Administrator Password")
        title.setObjectName("PageTitle")
        desc = QLabel(
            "No administrator password is set yet. Create one now to protect Excel settings, "
            "Sticker Designer, Barcode Settings, Printer Settings, and Audit Logs.\n"
            f"Minimum {MIN_PASSWORD_LENGTH} characters. Stored locally using Argon2id hashing."
        )
        desc.setObjectName("PageSubtitle")
        desc.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(desc)

        self._pw1 = QLineEdit()
        self._pw1.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw1.setPlaceholderText("Enter new administrator password")
        self._pw2 = QLineEdit()
        self._pw2.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw2.setPlaceholderText("Confirm administrator password")
        self._pw2.returnPressed.connect(self._on_submit)

        lbl1 = QLabel("NEW PASSWORD")
        lbl1.setObjectName("FieldLabel")
        lbl2 = QLabel("CONFIRM PASSWORD")
        lbl2.setObjectName("FieldLabel")
        root.addWidget(lbl1)
        root.addWidget(self._pw1)
        root.addWidget(lbl2)
        root.addWidget(self._pw2)

        self._error_lbl = QLabel("")
        self._error_lbl.setObjectName("ErrorText")
        self._error_lbl.setWordWrap(True)
        self._error_lbl.setVisible(False)
        root.addWidget(self._error_lbl)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Set Password & Unlock")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_submit)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        root.addLayout(btns)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        animate_dialog_open(self)

    def _on_submit(self) -> None:
        p1 = self._pw1.text()
        p2 = self._pw2.text()
        if len(p1) < MIN_PASSWORD_LENGTH:
            self._show_error(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
            return
        if p1 != p2:
            self._show_error("Passwords do not match.")
            return
        try:
            self._auth.setup_admin_password(p1)
        except Exception as exc:
            self._show_error(getattr(exc, "user_message", str(exc)))
            return
        self.accept()

    def _show_error(self, msg: str) -> None:
        self._error_lbl.setText(msg)
        self._error_lbl.setVisible(True)


class AdminLoginDialog(QDialog):
    """Administrator password prompt to unlock protected settings."""

    def __init__(self, auth_service: AuthService, reason: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._auth = auth_service
        self.setWindowTitle("Administrator Login")
        self.setMinimumWidth(390)
        self.setModal(True)
        self._build_ui(reason)

    def _build_ui(self, reason: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)

        title = QLabel("Unlock Administration Area")
        title.setObjectName("PageTitle")
        desc_text = reason or "Enter the administrator password to access protected configuration."
        desc = QLabel(desc_text)
        desc.setObjectName("PageSubtitle")
        desc.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(desc)

        lbl = QLabel("ADMINISTRATOR PASSWORD")
        lbl.setObjectName("FieldLabel")
        self._pw_input = QLineEdit()
        self._pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._pw_input.setPlaceholderText("Enter password")
        self._pw_input.returnPressed.connect(self._on_login)
        root.addWidget(lbl)
        root.addWidget(self._pw_input)

        self._error_lbl = QLabel("")
        self._error_lbl.setObjectName("ErrorText")
        self._error_lbl.setVisible(False)
        root.addWidget(self._error_lbl)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        login_btn = QPushButton("Unlock Admin Area")
        login_btn.setObjectName("PrimaryButton")
        login_btn.clicked.connect(self._on_login)
        btns.addWidget(cancel_btn)
        btns.addWidget(login_btn)
        root.addLayout(btns)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        animate_dialog_open(self)

    def _on_login(self) -> None:
        if self._auth.unlock_admin(self._pw_input.text()):
            self.accept()
            return
        self._error_lbl.setText("Incorrect administrator password.")
        self._error_lbl.setVisible(True)
        self._pw_input.selectAll()
        self._pw_input.setFocus()


class ProductSelectionDialog(QDialog):
    """Selection dialog displayed when a partial Product Name search matches multiple items."""

    def __init__(
        self,
        query: str,
        matches: list[ProductRecord],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._matches = matches
        self.selected_product: Optional[ProductRecord] = None
        self.setWindowTitle(f"Select Product — Matches for '{query}'")
        self.resize(680, 400)
        self.setModal(True)
        self._build_ui(query)

    def _build_ui(self, query: str) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(10)

        hdr = QLabel(f"{len(self._matches)} products matched '{query}'")
        hdr.setObjectName("SectionTitle")
        sub = QLabel("Verify the exact Item No. and Product Name before loading.")
        sub.setObjectName("PageSubtitle")
        root.addWidget(hdr)
        root.addWidget(sub)

        self._table = QTableWidget(len(self._matches), 4)
        self._table.setHorizontalHeaderLabels(["Item No.", "Product Name", "Barcode No.", "Lines"])
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(32)
        h = self._table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)

        for idx, rec in enumerate(self._matches):
            item_cell = QTableWidgetItem(rec.item_no)
            name_cell = QTableWidgetItem(rec.product_name)
            bc_cell = QTableWidgetItem(rec.barcode_no or "Missing")
            lines_cell = QTableWidgetItem(f"{rec.populated_count} / 6")
            lines_cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(idx, 0, item_cell)
            self._table.setItem(idx, 1, name_cell)
            self._table.setItem(idx, 2, bc_cell)
            self._table.setItem(idx, 3, lines_cell)

        if self._matches:
            self._table.selectRow(0)
        self._table.doubleClicked.connect(self._accept_selected)
        root.addWidget(self._table, stretch=1)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        select_btn = QPushButton("Load Selected Product")
        select_btn.setObjectName("PrimaryButton")
        select_btn.clicked.connect(self._accept_selected)
        btns.addWidget(cancel_btn)
        btns.addWidget(select_btn)
        root.addLayout(btns)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        animate_dialog_open(self)

    def _accept_selected(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            return
        self.selected_product = self._matches[rows[0].row()]
        self.accept()
