"""Application Settings configuration page."""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from config.settings import LOGS_DIR, PROFILES_DIR, AppSettings, get_settings
from src.core.profile_manager import ProfileManager
from src.gui.styles import DARK_THEME_QSS, LIGHT_THEME_QSS
from src.utils.logger import get_logger

logger = get_logger(__name__)


class SettingsPage(QWidget):
    """Page for configuring application preferences, themes, backup behaviors, and system info."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile_mgr = ProfileManager()
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        # Header
        lbl_title = QLabel("Application Settings & Preferences")
        lbl_title.setProperty("class", "PageTitle")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Manage persistent application appearance, default output directories, backup behaviors, "
            "and inspect runtime diagnostics."
        )
        lbl_desc.setProperty("class", "PageSubtitle")
        layout.addWidget(lbl_desc)

        settings = get_settings()

        # 1. Preferences Form Card
        form_frame = QFrame()
        form_frame.setProperty("class", "CardPanel")
        form_layout = QVBoxLayout(form_frame)
        form_layout.setContentsMargins(20, 16, 20, 16)
        form_layout.setSpacing(14)

        lbl_pref = QLabel("GENERAL PREFERENCES")
        lbl_pref.setProperty("class", "StatCardLabel")
        form_layout.addWidget(lbl_pref)

        # Theme selection
        row_theme = QHBoxLayout()
        lbl_theme = QLabel("Application Appearance Theme:")
        lbl_theme.setFixedWidth(220)
        self.combo_theme = QComboBox()
        self.combo_theme.addItems(["Dark (Industrial Slate)", "Light (High Contrast)"])
        if settings.theme == "light":
            self.combo_theme.setCurrentIndex(1)
        else:
            self.combo_theme.setCurrentIndex(0)
        self.combo_theme.currentIndexChanged.connect(self._on_theme_changed)
        row_theme.addWidget(lbl_theme)
        row_theme.addWidget(self.combo_theme)
        row_theme.addStretch()
        form_layout.addLayout(row_theme)

        # Default Output Directory
        row_dir = QHBoxLayout()
        lbl_out_dir = QLabel("Default Output Directory:")
        lbl_out_dir.setFixedWidth(220)
        self.txt_out_dir = QLineEdit(settings.default_output_dir)
        self.txt_out_dir.setPlaceholderText("Leave empty for same directory as input file")
        btn_browse_dir = QPushButton("Browse...")
        btn_browse_dir.setProperty("class", "SecondaryButton")
        btn_browse_dir.clicked.connect(self._browse_output_dir)
        row_dir.addWidget(lbl_out_dir)
        row_dir.addWidget(self.txt_out_dir)
        row_dir.addWidget(btn_browse_dir)
        form_layout.addLayout(row_dir)

        # Default profile
        row_prof = QHBoxLayout()
        lbl_def_prof = QLabel("Default Validation Profile:")
        lbl_def_prof.setFixedWidth(220)
        self.combo_def_prof = QComboBox()
        profiles = self.profile_mgr.list_profiles()
        self.combo_def_prof.addItems(profiles)
        if settings.default_profile in profiles:
            self.combo_def_prof.setCurrentText(settings.default_profile)
        row_prof.addWidget(lbl_def_prof)
        row_prof.addWidget(self.combo_def_prof)
        row_prof.addStretch()
        form_layout.addLayout(row_prof)

        # Default Matching Key (for comparison & UUIDs)
        row_key = QHBoxLayout()
        lbl_def_key = QLabel("Default Comparison Identifier:")
        lbl_def_key.setFixedWidth(220)
        self.txt_def_key = QLineEdit(settings.default_matching_key)
        self.txt_def_key.setPlaceholderText("e.g. tagName, uuid, id")
        self.txt_def_key.setFixedWidth(220)
        row_key.addWidget(lbl_def_key)
        row_key.addWidget(self.txt_def_key)
        row_key.addStretch()
        form_layout.addLayout(row_key)

        # Backup preferences
        self.chk_backup = QCheckBox("Automatically create timestamped .bak files before overwriting any file")
        self.chk_backup.setChecked(settings.auto_backup)
        form_layout.addWidget(self.chk_backup)

        layout.addWidget(form_frame)

        # 2. System Diagnostics & Environment Info Card
        sys_frame = QFrame()
        sys_frame.setProperty("class", "CardPanel")
        sys_layout = QVBoxLayout(sys_frame)
        sys_layout.setContentsMargins(20, 16, 20, 16)
        sys_layout.setSpacing(10)

        lbl_sys = QLabel("SYSTEM & RUNTIME DIAGNOSTICS")
        lbl_sys.setProperty("class", "StatCardLabel")
        sys_layout.addWidget(lbl_sys)

        sys_grid = QHBoxLayout()
        sys_info_text = (
            f"<b>Application:</b> {settings.app_name} v{settings.app_version} &nbsp;|&nbsp; "
            f"<b>Python:</b> {platform.python_version()} &nbsp;|&nbsp; "
            f"<b>Platform:</b> {platform.system()} {platform.release()} ({platform.architecture()[0]})<br>"
            f"<b>Profiles Directory:</b> {PROFILES_DIR}<br>"
            f"<b>Logs Directory:</b> {LOGS_DIR}"
        )
        lbl_sys_details = QLabel(sys_info_text)
        lbl_sys_details.setStyleSheet("color: #CDD6F4; font-size: 12px; line-height: 1.4;")
        sys_grid.addWidget(lbl_sys_details)
        sys_grid.addStretch()

        btn_logs = QPushButton("Open Logs Folder")
        btn_logs.setProperty("class", "SecondaryButton")
        btn_logs.clicked.connect(self._open_logs)
        sys_grid.addWidget(btn_logs)
        sys_layout.addLayout(sys_grid)

        layout.addWidget(sys_frame)

        # Buttons Bar
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        self.btn_save = QPushButton("Save Preferences")
        self.btn_save.setProperty("class", "PrimaryButton")
        self.btn_save.clicked.connect(self._save_preferences)
        btn_layout.addWidget(self.btn_save)

        self.btn_reset = QPushButton("Reset to Defaults")
        self.btn_reset.setProperty("class", "SecondaryButton")
        self.btn_reset.clicked.connect(self._reset_defaults)
        btn_layout.addWidget(self.btn_reset)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        layout.addStretch()

    def _browse_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Default Output Directory")
        if folder:
            self.txt_out_dir.setText(folder)

    def _on_theme_changed(self, index: int) -> None:
        app = QApplication.instance()
        if not app:
            return
        if index == 1:
            app.setStyleSheet(LIGHT_THEME_QSS)
        else:
            app.setStyleSheet(DARK_THEME_QSS)

    def _save_preferences(self) -> None:
        settings = get_settings()
        settings.theme = "light" if self.combo_theme.currentIndex() == 1 else "dark"
        settings.default_output_dir = self.txt_out_dir.text().strip()
        settings.default_profile = self.combo_def_prof.currentText()
        settings.default_matching_key = self.txt_def_key.text().strip() or "tagName"
        settings.auto_backup = self.chk_backup.isChecked()

        if settings.save():
            QMessageBox.information(self, "Preferences Saved", "Settings successfully saved to disk.")
        else:
            QMessageBox.critical(self, "Error", "Failed to save settings to disk.")

    def _reset_defaults(self) -> None:
        reply = QMessageBox.question(
            self,
            "Reset Preferences",
            "Are you sure you want to restore factory default settings?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.combo_theme.setCurrentIndex(0)
            self.txt_out_dir.clear()
            self.txt_def_key.setText("tagName")
            self.chk_backup.setChecked(True)
            if "solar_inverter_profile.json" in self.profile_mgr.list_profiles():
                self.combo_def_prof.setCurrentText("solar_inverter_profile.json")
            self._save_preferences()

    def _open_logs(self) -> None:
        try:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(str(LOGS_DIR))
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(LOGS_DIR)])
        except Exception as err:
            QMessageBox.warning(self, "Logs Folder", f"Could not open logs folder:\n{err}")
