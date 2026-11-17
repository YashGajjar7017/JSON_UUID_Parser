"""Application lifecycle, QApplication setup, and styling manager."""

from __future__ import annotations

import sys
import traceback

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from config.settings import APP_ICON_PNG, get_settings
from src.gui.main_window import MainWindow
from src.gui.styles import DARK_THEME_QSS
from src.utils.logger import get_logger, setup_logging

logger = get_logger(__name__)


def setup_windows_app_id() -> None:
    """Set process AppUserModelID so Windows taskbar displays custom application icon."""
    if sys.platform == "win32":
        try:
            import ctypes
            app_id = "com.jsonconfigdoctor.desktop.v1"
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception as err:
            logger.debug("Could not set Windows AppUserModelID: %s", err)


def exception_hook(exctype, value, tb):
    """Global handler for unhandled exceptions to prevent silent crashes."""
    err_msg = "".join(traceback.format_exception(exctype, value, tb))
    logger.critical("Unhandled exception encountered:\n%s", err_msg)

    # Show native alert box if QApplication is active
    if QApplication.instance():
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle("Application Error")
        msg_box.setText("An unexpected error occurred in JSON Config Doctor.")
        msg_box.setInformativeText(str(value))
        msg_box.setDetailedText(err_msg)
        msg_box.exec()
    else:
        sys.__excepthook__(exctype, value, tb)


def create_app() -> QApplication:
    """Create and configure the Qt Application instance."""
    setup_logging()
    setup_windows_app_id()
    sys.excepthook = exception_hook

    settings = get_settings()

    app = QApplication(sys.argv)
    app.setApplicationName(settings.app_name)
    app.setApplicationVersion(settings.app_version)
    app.setOrganizationName(settings.organization)

    # Set Application Window Icon
    if APP_ICON_PNG.exists():
        app_icon = QIcon(str(APP_ICON_PNG))
        app.setWindowIcon(app_icon)
        logger.info("Application icon configured from %s", APP_ICON_PNG)

    # Apply dark stylesheet
    app.setStyleSheet(DARK_THEME_QSS)

    return app


def run_app() -> int:
    """Bootstrap and run the GUI application loop."""
    app = create_app()
    window = MainWindow()
    window.show()
    return app.exec()

