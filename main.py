"""SmartLabel application entry point."""

from __future__ import annotations

from pathlib import Path
import ctypes
import logging
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.main_window import SmartLabelMainWindow
from app.state import SmartLabelController
from app.theme import apply_theme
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

    controller = SmartLabelController()
    apply_theme(app, mode=controller.settings.theme_mode)
    custom_icon = (
        Path(controller.settings.shortcut_icon_path)
        if controller.settings.shortcut_icon_path
        else None
    )
    icon_path = custom_icon if (custom_icon and custom_icon.is_file()) else get_app_icon_path()
    if icon_path.is_file():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = SmartLabelMainWindow(controller=controller)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
