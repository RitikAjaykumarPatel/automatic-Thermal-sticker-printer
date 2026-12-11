"""SmartLabel application entry point."""

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from app.main_window import SmartLabelMainWindow
from app.state import SmartLabelController
from config.constants import APP_NAME
from config.logging_config import setup_logging


def main() -> int:
    log_path = setup_logging()
    logger = logging.getLogger("smartlabel.main")
    logger.info("Starting %s (log file: %s)", APP_NAME, log_path)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")

    controller = SmartLabelController()
    window = SmartLabelMainWindow(controller=controller)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
