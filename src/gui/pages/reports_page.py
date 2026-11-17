"""Reports and audit trail viewer page."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.settings import LOGS_DIR
from src.core.models import IssueSeverity, ValidationIssue, ValidationResult
from src.core.reporter import ReportGenerator
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ReportsPage(QWidget):
    """Page for reviewing and exporting validation reports."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        # Header
        lbl_title = QLabel("Validation Reports & Audit Trail")
        lbl_title.setProperty("class", "PageTitle")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Review session audit history and generate shareable HTML and JSON validation reports."
        )
        lbl_desc.setProperty("class", "PageSubtitle")
        layout.addWidget(lbl_desc)

        # Actions
        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(12)

        self.btn_export_html = QPushButton("Export Sample HTML Report...")
        self.btn_export_html.setProperty("class", "PrimaryButton")
        self.btn_export_html.clicked.connect(self._export_sample_html)
        actions_layout.addWidget(self.btn_export_html)

        self.btn_view_logs = QPushButton("Open Logs Folder")
        self.btn_view_logs.setProperty("class", "SecondaryButton")
        self.btn_view_logs.clicked.connect(self._open_logs_dir)
        actions_layout.addWidget(self.btn_view_logs)

        actions_layout.addStretch()
        layout.addLayout(actions_layout)

        # Audit History Table
        self.table_history = QTableWidget()
        self.table_history.setColumnCount(5)
        self.table_history.setHorizontalHeaderLabels(["Timestamp", "Target File", "Profile", "Status", "Errors/Warnings"])
        self.table_history.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_history.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_history.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_history.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table_history.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        # Add initial sample row
        self.table_history.setRowCount(1)
        self.table_history.setItem(0, 0, QTableWidgetItem("Session Initialized"))
        self.table_history.setItem(0, 1, QTableWidgetItem("Ready for file validation"))
        self.table_history.setItem(0, 2, QTableWidgetItem("solar_inverter_profile.json"))
        item_status = QTableWidgetItem("ACTIVE")
        item_status.setForeground(Qt.GlobalColor.green)
        self.table_history.setItem(0, 3, item_status)
        self.table_history.setItem(0, 4, QTableWidgetItem("0 / 0"))

        layout.addWidget(self.table_history)

    def _export_sample_html(self) -> None:
        """Export an HTML report demonstration."""
        sample_result = ValidationResult(
            is_valid=False,
            file_path="inverter_config_plant_01.json",
            profile_name="solar_inverter_profile.json",
            issues=[
                ValidationIssue(
                    severity=IssueSeverity.ERROR,
                    message="Duplicate unique field 'tagName' with value 'INV_ACTIVE_POWER' found",
                    path="$.registers[2].tagName",
                    line=42,
                    column=18,
                    suggestion="Ensure each register tagName is globally unique.",
                ),
                ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    message="Baud rate 14400 is not standard for Modbus RTU",
                    path="$.communication.baudRate",
                    line=12,
                    column=17,
                    suggestion="Use standard baud rates: 9600, 19200, 38400, or 115200.",
                ),
            ],
        )

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Audit Report",
            "validation_report.html",
            "HTML Files (*.html);;All Files (*.*)",
        )
        if save_path:
            html = ReportGenerator.generate_validation_html(sample_result)
            try:
                with open(save_path, "w", encoding="utf-8") as f:
                    f.write(html)
                QMessageBox.information(self, "Report Exported", f"Report saved to:\n{save_path}")
            except Exception as err:
                QMessageBox.critical(self, "Export Error", f"Failed to save report: {err}")

    def _open_logs_dir(self) -> None:
        """Open system logs folder in explorer."""
        import subprocess
        try:
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(["explorer", str(LOGS_DIR)])
        except Exception as err:
            logger.error("Could not open logs dir: %s", err)

