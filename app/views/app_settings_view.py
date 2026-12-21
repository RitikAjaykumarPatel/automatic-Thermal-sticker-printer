"""Application Settings, Security, Password Management, and Audit Log view."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QIntValidator
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from config.constants import APP_NAME, APP_VERSION, get_runtime_data_dir
from models.exceptions import SmartLabelError
from services.auth_service import MIN_PASSWORD_LENGTH
from services.shortcut_service import (
    create_desktop_shortcut,
    desktop_shortcut_exists,
    get_desktop_dir,
    get_desktop_shortcut_path,
    open_desktop_folder,
    remove_desktop_shortcut,
    resolve_launch_target,
)


class AppSettingsView(QWidget):
    """Workflow preferences, security settings, password change, audit log, and logs."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_settings()
        self._ctrl.audit_updated.connect(self.refresh_audit_log)

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content.setObjectName("TransparentContainer")
        root = QVBoxLayout(content)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Workflow & Security Policy Card
        pref_card = QFrame()
        pref_card.setObjectName("Card")
        pc = QVBoxLayout(pref_card)
        pc.setContentsMargins(18, 16, 18, 16)
        pc.setSpacing(12)

        t = QLabel("Application & Security Policy")
        t.setObjectName("SectionTitle")
        pc.addWidget(t)

        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self._auto_lock_input = QLineEdit()
        self._auto_lock_input.setValidator(QIntValidator(1, 120, self))
        self._auto_lock_input.setMaxLength(3)
        self._auto_lock_input.setMaximumWidth(80)
        self._auto_lock_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._auto_lock_input.setPlaceholderText("1–120")

        timeout_row = QHBoxLayout()
        timeout_row.setSpacing(8)
        timeout_row.addWidget(self._auto_lock_input)
        timeout_unit_lbl = QLabel("minutes")
        timeout_unit_lbl.setStyleSheet("font-weight: 500; background: transparent;")
        timeout_row.addWidget(timeout_unit_lbl)
        timeout_row.addStretch(1)

        self._dup_warn_chk = QCheckBox("Warn operator when duplicate Item Nos. exist")
        self._auto_focus_chk = QCheckBox("Auto-focus search input on launch")
        self._clear_after_print_chk = QCheckBox("Clear search automatically after successful print")
        self._allow_op_history_chk = QCheckBox("Allow Operators to view Print History")

        form.addRow("Admin Auto-Lock Timeout:", timeout_row)
        form.addRow("", self._dup_warn_chk)
        form.addRow("", self._auto_focus_chk)
        form.addRow("", self._clear_after_print_chk)
        form.addRow("", self._allow_op_history_chk)
        pc.addLayout(form)

        self._save_btn = QPushButton("Save Application Settings")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._save_settings)
        btn_row = QHBoxLayout()
        btn_row.addWidget(self._save_btn)
        btn_row.addStretch(1)
        pc.addLayout(btn_row)
        root.addWidget(pref_card)

        # Administrator Password Management Card
        pw_card = QFrame()
        pw_card.setObjectName("Card")
        pwl = QVBoxLayout(pw_card)
        pwl.setContentsMargins(18, 16, 18, 16)
        pwl.setSpacing(10)

        pwt = QLabel("Administrator Password Management (Argon2id)")
        pwt.setObjectName("SectionTitle")
        pwl.addWidget(pwt)

        pw_form = QFormLayout()
        pw_form.setHorizontalSpacing(14)
        pw_form.setVerticalSpacing(10)
        pw_form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        pw_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self._curr_pw = QLineEdit()
        self._curr_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self._new_pw1 = QLineEdit()
        self._new_pw1.setEchoMode(QLineEdit.EchoMode.Password)
        self._new_pw1.setPlaceholderText(f"Minimum {MIN_PASSWORD_LENGTH} characters")
        self._new_pw2 = QLineEdit()
        self._new_pw2.setEchoMode(QLineEdit.EchoMode.Password)
        pw_form.addRow("Current Password:", self._curr_pw)
        pw_form.addRow("New Password:", self._new_pw1)
        pw_form.addRow("Confirm New Password:", self._new_pw2)
        pwl.addLayout(pw_form)

        self._change_pw_btn = QPushButton("Change Administrator Password")
        self._change_pw_btn.clicked.connect(self._change_password)
        pw_btn_row = QHBoxLayout()
        pw_btn_row.addWidget(self._change_pw_btn)
        pw_btn_row.addStretch(1)
        pwl.addLayout(pw_btn_row)
        root.addWidget(pw_card)

        # Administrator Audit Log Card
        audit_card = QFrame()
        audit_card.setObjectName("Card")
        al = QVBoxLayout(audit_card)
        al.setContentsMargins(18, 16, 18, 16)
        al.setSpacing(10)

        ahdr = QHBoxLayout()
        at = QLabel("Administrator Audit Log (Secrets Redacted)")
        at.setObjectName("SectionTitle")
        self._audit_search = QLineEdit()
        self._audit_search.setMinimumWidth(220)
        self._audit_search.setPlaceholderText("Filter audit events...")
        self._audit_search.textChanged.connect(self.refresh_audit_log)
        self._audit_refresh_btn = QPushButton("Refresh")
        self._audit_refresh_btn.clicked.connect(self.refresh_audit_log)
        ahdr.addWidget(at)
        ahdr.addStretch(1)
        ahdr.addWidget(self._audit_search)
        ahdr.addWidget(self._audit_refresh_btn)
        al.addLayout(ahdr)

        self._audit_table = QTableWidget(0, 5)
        self._audit_table.setHorizontalHeaderLabels(
            ["Timestamp", "Action", "Setting", "Previous → New", "Details"]
        )
        self._audit_table.setMinimumHeight(180)
        self._audit_table.setAlternatingRowColors(True)
        self._audit_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._audit_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._audit_table.verticalHeader().setVisible(False)
        self._audit_table.verticalHeader().setDefaultSectionSize(32)
        ah = self._audit_table.horizontalHeader()
        ah.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        ah.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        ah.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        ah.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        ah.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self._audit_table.setColumnWidth(3, 180)
        al.addWidget(self._audit_table)
        root.addWidget(audit_card)

        # Desktop Shortcut Card
        shortcut_card = QFrame()
        shortcut_card.setObjectName("Card")
        sc = QVBoxLayout(shortcut_card)
        sc.setContentsMargins(18, 16, 18, 16)
        sc.setSpacing(10)

        sc_hdr = QHBoxLayout()
        sc_title = QLabel("Desktop Shortcut & Quick Launch")
        sc_title.setObjectName("SectionTitle")
        self._shortcut_badge = StatusBadge("Not Created", "neutral")
        sc_hdr.addWidget(sc_title)
        sc_hdr.addStretch(1)
        sc_hdr.addWidget(self._shortcut_badge)
        sc.addLayout(sc_hdr)

        self._shortcut_info_lbl = QLabel()
        self._shortcut_info_lbl.setObjectName("PageSubtitle")
        self._shortcut_info_lbl.setWordWrap(True)
        sc.addWidget(self._shortcut_info_lbl)

        sf = QFormLayout()
        sf.setHorizontalSpacing(14)
        sf.setVerticalSpacing(10)
        sf.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        sf.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self._shortcut_exe_input = QLineEdit()
        self._shortcut_exe_input.setPlaceholderText("Default SmartLabel launch target")
        exe_btn = QPushButton("Browse...")
        exe_btn.clicked.connect(self._browse_shortcut_exe)
        er = QHBoxLayout()
        er.addWidget(self._shortcut_exe_input, stretch=1)
        er.addWidget(exe_btn)
        sf.addRow("Executable:", er)

        self._shortcut_icon_input = QLineEdit()
        self._shortcut_icon_input.setPlaceholderText("Default app icon (.ico)")
        icon_btn = QPushButton("Browse...")
        icon_btn.clicked.connect(self._browse_shortcut_icon)
        ir = QHBoxLayout()
        ir.addWidget(self._shortcut_icon_input, stretch=1)
        ir.addWidget(icon_btn)
        sf.addRow("Icon (.ico):", ir)
        sc.addLayout(sf)

        sc_btns = QHBoxLayout()
        self._create_shortcut_btn = QPushButton("Create Desktop Shortcut")
        self._create_shortcut_btn.clicked.connect(self._create_shortcut)
        open_desk_btn = QPushButton("Open Desktop Folder")
        open_desk_btn.clicked.connect(self._open_desktop_folder)
        self._remove_shortcut_btn = QPushButton("Remove Shortcut")
        self._remove_shortcut_btn.setObjectName("DangerButton")
        self._remove_shortcut_btn.clicked.connect(self._remove_shortcut)
        sc_btns.addWidget(self._create_shortcut_btn)
        sc_btns.addWidget(open_desk_btn)
        sc_btns.addWidget(self._remove_shortcut_btn)
        sc_btns.addStretch(1)
        sc.addLayout(sc_btns)
        root.addWidget(shortcut_card)

        # Diagnostic Log Card
        log_card = QFrame()
        log_card.setObjectName("Card")
        lc = QVBoxLayout(log_card)
        lc.setContentsMargins(18, 16, 18, 16)
        lc.setSpacing(8)
        lhdr = QHBoxLayout()
        lt = QLabel(f"{APP_NAME} v{APP_VERSION} • Diagnostic Logs (Secrets Redacted)")
        lt.setObjectName("SectionTitle")
        rlog_btn = QPushButton("Reload Log")
        rlog_btn.clicked.connect(self._load_logs)
        lhdr.addWidget(lt)
        lhdr.addStretch(1)
        lhdr.addWidget(rlog_btn)
        lc.addLayout(lhdr)
        dir_lbl = QLabel(f"Local Storage Directory: {get_runtime_data_dir()}")
        dir_lbl.setObjectName("PageSubtitle")
        lc.addWidget(dir_lbl)
        self._log_viewer = QPlainTextEdit()
        self._log_viewer.setReadOnly(True)
        self._log_viewer.setMinimumHeight(150)
        lc.addWidget(self._log_viewer)
        root.addWidget(log_card)

        scroll.setWidget(content)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        self.refresh_audit_log()
        self._load_logs()

    def _load_settings(self) -> None:
        s = self._ctrl.settings
        self._auto_lock_input.setText(str(s.security.auto_lock_minutes))
        self._dup_warn_chk.setChecked(s.warn_on_duplicate_item)
        self._auto_focus_chk.setChecked(s.auto_focus_search_input)
        self._clear_after_print_chk.setChecked(s.clear_search_after_print)
        self._allow_op_history_chk.setChecked(s.security.allow_operator_history)
        self._shortcut_exe_input.setText(s.shortcut_executable_path)
        self._shortcut_icon_input.setText(s.shortcut_icon_path)
        self._refresh_shortcut_status()

    def _save_settings(self) -> None:
        raw_timeout = self._auto_lock_input.text().strip()
        if not raw_timeout or not raw_timeout.isdigit():
            QMessageBox.warning(
                self,
                "Invalid Auto-Lock Timeout",
                "Enter a valid whole number between 1 and 120 minutes.",
            )
            self._auto_lock_input.setFocus()
            return
        timeout_minutes = int(raw_timeout)
        if timeout_minutes < 1 or timeout_minutes > 120:
            QMessageBox.warning(
                self,
                "Invalid Auto-Lock Timeout",
                "Admin Auto-Lock Timeout must be between 1 and 120 minutes.",
            )
            self._auto_lock_input.setFocus()
            return

        s = self._ctrl.settings.model_copy(deep=True)
        s.security.auto_lock_minutes = timeout_minutes
        s.warn_on_duplicate_item = self._dup_warn_chk.isChecked()
        s.auto_focus_search_input = self._auto_focus_chk.isChecked()
        s.clear_search_after_print = self._clear_after_print_chk.isChecked()
        s.security.allow_operator_history = self._allow_op_history_chk.isChecked()
        s.shortcut_executable_path = self._shortcut_exe_input.text().strip()
        s.shortcut_icon_path = self._shortcut_icon_input.text().strip()
        try:
            self._ctrl.save_settings(s, audit_action="App & Security Settings Updated")
            QMessageBox.information(self, "Settings Saved", "Application and security settings updated.")
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Save Failed", exc.user_message)

    def _change_password(self) -> None:
        curr = self._curr_pw.text()
        p1 = self._new_pw1.text()
        p2 = self._new_pw2.text()
        if p1 != p2:
            QMessageBox.warning(self, "Password Mismatch", "New passwords do not match.")
            return
        try:
            self._ctrl.change_admin_password(curr, p1)
            self._curr_pw.clear()
            self._new_pw1.clear()
            self._new_pw2.clear()
            QMessageBox.information(self, "Password Updated", "Administrator password has been changed.")
        except SmartLabelError as exc:
            QMessageBox.critical(self, "Password Change Failed", exc.user_message)

    def refresh_audit_log(self) -> None:
        entries = self._ctrl.audit_service.query_logs(search_text=self._audit_search.text())
        self._audit_table.setRowCount(len(entries))
        for idx, e in enumerate(entries):
            diff = f"{e.previous_value} → {e.new_value}" if (e.previous_value or e.new_value) else ""
            self._audit_table.setItem(idx, 0, QTableWidgetItem(e.timestamp.strftime("%Y-%m-%d %H:%M:%S")))
            self._audit_table.setItem(idx, 1, QTableWidgetItem(e.action))
            self._audit_table.setItem(idx, 2, QTableWidgetItem(e.setting_name))
            self._audit_table.setItem(idx, 3, QTableWidgetItem(diff))
            self._audit_table.setItem(idx, 4, QTableWidgetItem(e.details))

    def _load_logs(self) -> None:
        log_path = Path(get_runtime_data_dir()) / "logs" / "smartlabel.log"
        if not log_path.is_file():
            self._log_viewer.setPlainText("No log entries recorded yet.")
            return
        try:
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-150:]
            self._log_viewer.setPlainText("\n".join(lines))
        except OSError as exc:
            self._log_viewer.setPlainText(f"Unable to read log file: {exc}")

    def _browse_shortcut_exe(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select SmartLabel Executable", self._shortcut_exe_input.text().strip(), "Executables (*.exe)"
        )
        if path:
            self._shortcut_exe_input.setText(path)
            self._refresh_shortcut_status()

    def _browse_shortcut_icon(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Shortcut Icon", self._shortcut_icon_input.text().strip(), "Icon Files (*.ico)"
        )
        if path:
            self._shortcut_icon_input.setText(path)
            if Path(path).is_file():
                icon = QIcon(path)
                app = QApplication.instance()
                if app:
                    app.setWindowIcon(icon)
            self._refresh_shortcut_status()

    def _refresh_shortcut_status(self) -> None:
        shortcut_path = get_desktop_shortcut_path()
        exists = desktop_shortcut_exists()
        exe_text = self._shortcut_exe_input.text().strip()
        icon_text = self._shortcut_icon_input.text().strip()
        try:
            target = resolve_launch_target(
                explicit_exe=Path(exe_text) if exe_text else None,
                explicit_icon=Path(icon_text) if icon_text else None,
            )
            details = f"Shortcut: {shortcut_path}\nLaunch target: {target.target_path}"
            err = ""
        except Exception as exc:
            details = f"Shortcut: {shortcut_path}\nError: {exc}"
            err = str(exc)

        if exists:
            self._shortcut_badge.set_status("Active" if not err else "Invalid", "success" if not err else "error")
            self._create_shortcut_btn.setText("Update Desktop Shortcut")
        else:
            self._shortcut_badge.set_status("Not Created" if not err else "Invalid", "neutral" if not err else "error")
            self._create_shortcut_btn.setText("Create Desktop Shortcut")
        self._remove_shortcut_btn.setEnabled(exists)
        self._shortcut_info_lbl.setText(details)

    def _create_shortcut(self) -> None:
        try:
            exe_text = self._shortcut_exe_input.text().strip()
            icon_text = self._shortcut_icon_input.text().strip()
            p = create_desktop_shortcut(
                explicit_exe=Path(exe_text) if exe_text else None,
                explicit_icon=Path(icon_text) if icon_text else None,
            )
            self._refresh_shortcut_status()
            QMessageBox.information(self, "Desktop Shortcut", f"Shortcut ready:\n{p}")
        except Exception as exc:
            QMessageBox.critical(self, "Shortcut Error", str(exc))

    def _remove_shortcut(self) -> None:
        try:
            if remove_desktop_shortcut():
                self._refresh_shortcut_status()
                QMessageBox.information(self, "Desktop Shortcut", "Desktop shortcut removed.")
        except Exception as exc:
            QMessageBox.critical(self, "Shortcut Error", str(exc))

    def _open_desktop_folder(self) -> None:
        try:
            open_desktop_folder(get_desktop_dir())
        except Exception as exc:
            QMessageBox.warning(self, "Open Desktop Failed", str(exc))
