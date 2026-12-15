"""Application Settings view: workflow preferences, mode switcher, and logs."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.state import SmartLabelController
from app.widgets.status_badge import StatusBadge
from config.constants import APP_NAME, APP_VERSION, get_runtime_data_dir
from models.settings import DataSourceMode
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
    """Manage general operator preferences, active data source switch, and diagnostic logs."""

    def __init__(self, controller: SmartLabelController, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._ctrl = controller
        self._build_ui()
        self._load_settings()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(14)

        # Preferences card
        pref_card = QFrame()
        pref_card.setObjectName("Card")
        pc = QVBoxLayout(pref_card)
        pc.setContentsMargins(16, 14, 16, 14)
        pc.setSpacing(12)

        title = QLabel("Operator Workflow & Application Settings")
        title.setObjectName("SectionTitle")
        pc.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)

        self._mode_combo = QComboBox()
        self._mode_combo.addItem("Excel Workbook Mode", DataSourceMode.EXCEL.value)
        self._mode_combo.addItem("Mock ERP Mode (Simulator)", DataSourceMode.MOCK_ERP.value)
        self._mode_combo.addItem("eCCOUNT ERP Mode", DataSourceMode.ERP.value)

        self._default_qty_spin = QSpinBox()
        self._default_qty_spin.setRange(1, 10000)

        self._dup_warn_chk = QCheckBox("Warn operator when duplicate Plan Numbers exist")
        self._auto_focus_chk = QCheckBox("Auto-focus Plan No. input on Dashboard launch")
        self._clear_after_print_chk = QCheckBox("Clear Plan No. automatically after successful print")

        form.addRow("Active Data Source:", self._mode_combo)
        form.addRow("Default Print Quantity:", self._default_qty_spin)
        form.addRow("", self._dup_warn_chk)
        form.addRow("", self._auto_focus_chk)
        form.addRow("", self._clear_after_print_chk)
        pc.addLayout(form)

        btn_row = QHBoxLayout()
        self._save_btn = QPushButton("Save Application Settings")
        self._save_btn.setObjectName("PrimaryButton")
        self._save_btn.clicked.connect(self._save_settings)
        btn_row.addWidget(self._save_btn)
        btn_row.addStretch(1)
        pc.addLayout(btn_row)
        root.addWidget(pref_card)

        # Desktop Shortcut & Access card
        shortcut_card = QFrame()
        shortcut_card.setObjectName("Card")
        sc = QVBoxLayout(shortcut_card)
        sc.setContentsMargins(16, 14, 16, 14)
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

        sc_btn_row = QHBoxLayout()
        self._create_shortcut_btn = QPushButton("Create Desktop Shortcut")
        self._create_shortcut_btn.setObjectName("PrimaryButton")
        self._create_shortcut_btn.clicked.connect(self._create_shortcut)

        self._open_desktop_btn = QPushButton("Open Desktop Folder")
        self._open_desktop_btn.clicked.connect(self._open_desktop_folder)

        self._remove_shortcut_btn = QPushButton("Remove Shortcut")
        self._remove_shortcut_btn.setObjectName("DangerButton")
        self._remove_shortcut_btn.clicked.connect(self._remove_shortcut)

        sc_btn_row.addWidget(self._create_shortcut_btn)
        sc_btn_row.addWidget(self._open_desktop_btn)
        sc_btn_row.addWidget(self._remove_shortcut_btn)
        sc_btn_row.addStretch(1)
        sc.addLayout(sc_btn_row)
        root.addWidget(shortcut_card)

        # Runtime & Diagnostic Logs card
        log_card = QFrame()
        log_card.setObjectName("Card")
        lc = QVBoxLayout(log_card)
        lc.setContentsMargins(16, 14, 16, 14)
        lc.setSpacing(10)

        hdr = QHBoxLayout()
        log_title = QLabel(f"{APP_NAME} v{APP_VERSION} • Diagnostic Logs (Credentials Redacted)")
        log_title.setObjectName("SectionTitle")
        self._refresh_logs_btn = QPushButton("Reload Log")
        self._refresh_logs_btn.clicked.connect(self._load_logs)
        hdr.addWidget(log_title)
        hdr.addStretch(1)
        hdr.addWidget(self._refresh_logs_btn)
        lc.addLayout(hdr)

        data_dir_lbl = QLabel(f"Local Storage Directory: {get_runtime_data_dir()}")
        data_dir_lbl.setObjectName("PageSubtitle")
        lc.addWidget(data_dir_lbl)

        self._log_viewer = QPlainTextEdit()
        self._log_viewer.setReadOnly(True)
        lc.addWidget(self._log_viewer, stretch=1)
        root.addWidget(log_card, stretch=1)

        self._load_logs()
        self._refresh_shortcut_status()

    def _load_settings(self) -> None:
        s = self._ctrl.settings
        idx = self._mode_combo.findData(s.active_data_source.value)
        if idx >= 0:
            self._mode_combo.setCurrentIndex(idx)
        self._default_qty_spin.setValue(s.default_quantity)
        self._dup_warn_chk.setChecked(s.warn_on_duplicate_plan)
        self._auto_focus_chk.setChecked(s.auto_focus_plan_input)
        self._clear_after_print_chk.setChecked(s.clear_plan_after_print)

    def _save_settings(self) -> None:
        s = self._ctrl.settings.model_copy(deep=True)
        s.active_data_source = DataSourceMode(self._mode_combo.currentData())
        s.default_quantity = int(self._default_qty_spin.value())
        s.warn_on_duplicate_plan = self._dup_warn_chk.isChecked()
        s.auto_focus_plan_input = self._auto_focus_chk.isChecked()
        s.clear_plan_after_print = self._clear_after_print_chk.isChecked()
        self._ctrl.save_settings(s)
        QMessageBox.information(self, "Settings Saved", "Application settings updated.")

    def _load_logs(self) -> None:
        log_path = Path(get_runtime_data_dir()) / "logs" / "smartlabel.log"
        if not log_path.is_file():
            self._log_viewer.setPlainText("No log entries recorded yet.")
            return
        try:
            text = log_path.read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()[-150:]
            self._log_viewer.setPlainText("\n".join(lines))
        except OSError as exc:
            self._log_viewer.setPlainText(f"Unable to read log file: {exc}")

    def _refresh_shortcut_status(self) -> None:
        shortcut_path = get_desktop_shortcut_path()
        exists = desktop_shortcut_exists()
        target = resolve_launch_target()
        if exists:
            self._shortcut_badge.set_status("Desktop Shortcut Active", "success")
            self._create_shortcut_btn.setText("Update Desktop Shortcut")
        else:
            self._shortcut_badge.set_status("Not Created", "neutral")
            self._create_shortcut_btn.setText("Create Desktop Shortcut")
        self._remove_shortcut_btn.setEnabled(exists)
        self._shortcut_info_lbl.setText(
            f"Shortcut location: {shortcut_path}\nLaunch target: {target.target_path}"
        )

    def _create_shortcut(self) -> None:
        try:
            shortcut_path = create_desktop_shortcut()
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Shortcut Error",
                f"Could not create desktop shortcut:\n{exc}",
            )
            return
        self._refresh_shortcut_status()
        QMessageBox.information(
            self,
            "Desktop Shortcut Created",
            f"SmartLabel shortcut is ready on your Desktop:\n{shortcut_path}",
        )

    def _remove_shortcut(self) -> None:
        try:
            removed = remove_desktop_shortcut()
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Shortcut Error",
                f"Could not remove desktop shortcut:\n{exc}",
            )
            return
        self._refresh_shortcut_status()
        if removed:
            QMessageBox.information(
                self,
                "Desktop Shortcut Removed",
                "The SmartLabel desktop shortcut has been removed.",
            )

    def _open_desktop_folder(self) -> None:
        try:
            open_desktop_folder(get_desktop_dir())
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Open Desktop Failed",
                f"Could not open Desktop folder:\n{exc}",
            )
