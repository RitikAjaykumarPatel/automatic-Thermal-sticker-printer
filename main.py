"""SmartLabel application entry point."""

from __future__ import annotations

import ctypes
import logging
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.main_window import SmartLabelMainWindow
from app.state import SmartLabelController
from config.constants import APP_NAME, APP_USER_MODEL_ID, get_app_icon_path
from config.logging_config import setup_logging


def _configure_windows_app_id() -> None:
    """Bind taskbar grouping and icon to SmartLabel on Windows."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def main() -> int:
    log_path = setup_logging()
    logger = logging.getLogger("smartlabel.main")
    logger.info("Starting %s (log file: %s)", APP_NAME, log_path)

    _configure_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    icon_path = get_app_icon_path()
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    controller = SmartLabelController()
    window = SmartLabelMainWindow(controller=controller)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
