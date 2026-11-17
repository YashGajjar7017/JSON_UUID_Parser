"""JSON Validator Page for single configuration analysis and reporting."""

from __future__ import annotations

from pathlib import Path
from typing import List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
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

from config.settings import get_settings
from src.core.models import IssueSeverity, ValidationIssue, ValidationResult
from src.core.profile_manager import ProfileManager
from src.core.reporter import ReportGenerator
from src.core.session_tracker import SessionTracker
from src.core.validator import JSONValidator
from src.gui.components.file_selector import FileSelectorWidget
from src.gui.components.stat_card import StatCardWidget
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ValidatorPage(QWidget):
    """Page for validating a single JSON configuration file."""

    send_to_corrector = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.validator = JSONValidator()
        self.profile_mgr = ProfileManager()
        self.current_file: str = ""
        self.last_result: ValidationResult | None = None
        self._all_issues: List[ValidationIssue] = []
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(14)

        # Header Section
        lbl_title = QLabel("JSON Validator")
        lbl_title.setProperty("class", "PageTitle")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Validate JSON syntax, structure, required parameters, data types, and uniqueness. "
            "Supports configurable profiles for solar inverters and generic JSON files."
        )
        lbl_desc.setProperty("class", "PageSubtitle")
        layout.addWidget(lbl_desc)

        # Controls Bar (Profile Selection + Action Buttons)
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(12)

        lbl_profile = QLabel("Validation Profile:")
        lbl_profile.setStyleSheet("color: #CDD6F4; font-weight: 500;")
        controls_layout.addWidget(lbl_profile)

        self.combo_profile = QComboBox()
        self.combo_profile.setMinimumWidth(260)
        profiles = self.profile_mgr.list_profiles()
        self.combo_profile.addItems(profiles)
        default_prof = get_settings().default_profile
        if default_prof in profiles:
            self.combo_profile.setCurrentText(default_prof)
        controls_layout.addWidget(self.combo_profile)

        controls_layout.addStretch()

        self.btn_export = QPushButton("Export Results...")
        self.btn_export.setProperty("class", "SecondaryButton")
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self._export_results)
        controls_layout.addWidget(self.btn_export)

        self.btn_fix = QPushButton("Fix in Auto-Corrector...")
        self.btn_fix.setProperty("class", "SecondaryButton")
        self.btn_fix.setStyleSheet("color: #A6E3A1; font-weight: bold;")
        self.btn_fix.setEnabled(False)
        self.btn_fix.clicked.connect(self._send_to_corrector)
        controls_layout.addWidget(self.btn_fix)

        self.btn_validate = QPushButton("Run Validation")
        self.btn_validate.setProperty("class", "PrimaryButton")
        self.btn_validate.setEnabled(False)
        self.btn_validate.clicked.connect(self._run_validation)
        controls_layout.addWidget(self.btn_validate)

        layout.addLayout(controls_layout)

        # File Selector Widget
        self.file_selector = FileSelectorWidget(
            title="Target JSON Configuration",
            description="Drag and drop a configuration file or browse from disk",
        )
        self.file_selector.file_selected.connect(self._on_file_selected)
        layout.addWidget(self.file_selector)

        # Summary Metric KPI Cards
        summary_layout = QHBoxLayout()
        summary_layout.setSpacing(12)

        self.card_total = StatCardWidget("Total Checks", "0", "#89B4FA")
        self.card_passed = StatCardWidget("Passed Checks", "0", "#A6E3A1")
        self.card_errors = StatCardWidget("Errors", "0", "#F38BA8")
        self.card_warnings = StatCardWidget("Warnings", "0", "#F9E2AF")

        summary_layout.addWidget(self.card_total)
        summary_layout.addWidget(self.card_passed)
        summary_layout.addWidget(self.card_errors)
        summary_layout.addWidget(self.card_warnings)
        layout.addLayout(summary_layout)

        # Filter & Search Bar
        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(10)

        lbl_filter = QLabel("Filter Severity:")
        lbl_filter.setStyleSheet("color: #A6ADC8; font-weight: 500;")
        filter_layout.addWidget(lbl_filter)

        self.combo_filter = QComboBox()
        self.combo_filter.addItems(["All Severities", "Errors Only", "Warnings Only", "Info Only"])
        self.combo_filter.currentIndexChanged.connect(self._apply_table_filters)
        filter_layout.addWidget(self.combo_filter)

        lbl_search = QLabel("Search:")
        lbl_search.setStyleSheet("color: #A6ADC8; font-weight: 500; margin-left: 12px;")
        filter_layout.addWidget(lbl_search)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Filter by TagName, Field, or Description...")
        self.txt_search.textChanged.connect(self._apply_table_filters)
        filter_layout.addWidget(self.txt_search)

        layout.addLayout(filter_layout)

        # Results Summary Status Banner
        self.lbl_status = QLabel("Load a JSON configuration file and click 'Run Validation' to inspect.")
        self.lbl_status.setStyleSheet("color: #A6ADC8; font-size: 13px; padding: 2px 0;")
        layout.addWidget(self.lbl_status)

        # Issues Table (7 columns required)
        self.table_issues = QTableWidget()
        self.table_issues.setColumnCount(7)
        self.table_issues.setHorizontalHeaderLabels([
            "Severity",
            "Field",
            "TagName",
            "Expected",
            "Actual",
            "Description",
            "Suggested Correction",
        ])
        header = self.table_issues.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        self.table_issues.setAlternatingRowColors(True)
        layout.addWidget(self.table_issues)

    def _on_file_selected(self, file_path: str) -> None:
        """Handle file selection from drag-and-drop or file dialog."""
        self.current_file = file_path
        self.btn_validate.setEnabled(bool(file_path))
        self.btn_export.setEnabled(False)
        self.last_result = None
        self._all_issues = []
        self._reset_metrics()

        if file_path:
            self.lbl_status.setText(f"File loaded: {Path(file_path).name}. Ready to validate.")
            self.lbl_status.setStyleSheet("color: #89B4FA; font-weight: bold;")
        else:
            self.lbl_status.setText("Load a JSON configuration file and click 'Run Validation' to inspect.")
            self.lbl_status.setStyleSheet("color: #A6ADC8;")
            self.table_issues.setRowCount(0)

    def _reset_metrics(self) -> None:
        """Clear KPI cards and table."""
        self.card_total.set_value("0")
        self.card_passed.set_value("0")
        self.card_errors.set_value("0")
        self.card_warnings.set_value("0")
        self.table_issues.setRowCount(0)

    def _run_validation(self) -> None:
        """Execute validation using the core engine."""
        if not self.current_file:
            return

        active_profile = self.combo_profile.currentText()
        logger.info("Validating %s using profile %s", self.current_file, active_profile)

        result: ValidationResult = self.validator.validate_file(self.current_file, profile_name=active_profile)
        self.last_result = result
        self._all_issues = result.issues

        # Update KPI Summary Cards
        self.card_total.set_value(result.total_checks)
        self.card_passed.set_value(result.passed_checks)
        self.card_errors.set_value(result.error_count)
        self.card_warnings.set_value(result.warning_count)

        self.btn_export.setEnabled(True)
        self.btn_fix.setEnabled(bool(result.issues))

        # Record operation in central tracker
        SessionTracker.get_instance().record_validation(
            file_path=self.current_file,
            is_valid=result.is_valid,
            error_count=result.error_count,
            warning_count=result.warning_count,
        )

        # Update status banner
        if result.is_valid and not result.issues:
            self.lbl_status.setText(
                f"VALIDATION PASSED: All {result.total_checks} checks passed with zero errors or warnings!"
            )
            self.lbl_status.setStyleSheet("color: #A6E3A1; font-weight: bold; font-size: 14px;")
        elif result.error_count == 0:
            self.lbl_status.setText(
                f"VALIDATION PASSED WITH NOTICES: {result.warning_count} Warning(s) identified. Total checks: {result.total_checks}."
            )
            self.lbl_status.setStyleSheet("color: #F9E2AF; font-weight: bold; font-size: 14px;")
        else:
            self.lbl_status.setText(
                f"VALIDATION FAILED: {result.error_count} Error(s), {result.warning_count} Warning(s). Total checks: {result.total_checks}."
            )
            self.lbl_status.setStyleSheet("color: #F38BA8; font-weight: bold; font-size: 14px;")

        self._apply_table_filters()

    def _apply_table_filters(self) -> None:
        """Filter table rows based on severity selection and search query."""
        if not self._all_issues:
            self.table_issues.setRowCount(0)
            return

        filter_mode = self.combo_filter.currentText()
        query = self.txt_search.text().strip().lower()

        filtered_issues: List[ValidationIssue] = []

        for issue in self._all_issues:
            # Severity check
            if filter_mode == "Errors Only" and issue.severity != IssueSeverity.ERROR:
                continue
            if filter_mode == "Warnings Only" and issue.severity != IssueSeverity.WARNING:
                continue
            if filter_mode == "Info Only" and issue.severity != IssueSeverity.INFO:
                continue

            # Query check
            if query:
                searchable = f"{issue.field} {issue.tag_name} {issue.description} {issue.suggestion} {issue.expected} {issue.actual}".lower()
                if query not in searchable:
                    continue

            filtered_issues.append(issue)

        self._populate_table(filtered_issues)

    def _populate_table(self, issues: List[ValidationIssue]) -> None:
        """Render issues in the 7-column table."""
        self.table_issues.setRowCount(len(issues))

        for row, issue in enumerate(issues):
            # 1. Severity
            item_sev = QTableWidgetItem(issue.severity.value)
            if issue.severity == IssueSeverity.ERROR:
                item_sev.setForeground(QColor("#F38BA8"))
                item_sev.setText(f"  {issue.severity.value}")
            elif issue.severity == IssueSeverity.WARNING:
                item_sev.setForeground(QColor("#F9E2AF"))
                item_sev.setText(f"  {issue.severity.value}")
            else:
                item_sev.setForeground(QColor("#89B4FA"))
                item_sev.setText(f"  {issue.severity.value}")
            item_sev.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_issues.setItem(row, 0, item_sev)

            # 2. Field
            self.table_issues.setItem(row, 1, QTableWidgetItem(issue.field))

            # 3. TagName
            item_tag = QTableWidgetItem(issue.tag_name)
            item_tag.setForeground(QColor("#89DCEB"))
            self.table_issues.setItem(row, 2, item_tag)

            # 4. Expected value/type
            item_exp = QTableWidgetItem(issue.expected or "-")
            item_exp.setForeground(QColor("#BAC2DE"))
            self.table_issues.setItem(row, 3, item_exp)

            # 5. Actual value/type
            item_act = QTableWidgetItem(issue.actual or "-")
            if issue.severity == IssueSeverity.ERROR:
                item_act.setForeground(QColor("#F38BA8"))
            self.table_issues.setItem(row, 4, item_act)

            # 6. Description
            self.table_issues.setItem(row, 5, QTableWidgetItem(issue.description))

            # 7. Suggested correction
            item_sug = QTableWidgetItem(issue.suggestion or "-")
            item_sug.setForeground(QColor("#A6E3A1"))
            self.table_issues.setItem(row, 6, item_sug)

    def _send_to_corrector(self) -> None:
        if self.current_file:
            self.send_to_corrector.emit(self.current_file)

    def _export_results(self) -> None:
        """Export validation findings to HTML, CSV, or JSON."""
        if not self.last_result:
            return

        stem = Path(self.current_file).stem if self.current_file else "validation_report"
        default_name = f"{stem}_report.html"

        save_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Validation Results",
            default_name,
            "HTML Report (*.html);;CSV Spreadsheet (*.csv);;JSON Data (*.json)",
        )

        if not save_path:
            return

        # Ensure correct extension based on chosen filter if user omitted it
        if "CSV" in selected_filter and not save_path.lower().endswith(".csv"):
            save_path += ".csv"
        elif "JSON" in selected_filter and not save_path.lower().endswith(".json"):
            save_path += ".json"
        elif "HTML" in selected_filter and not save_path.lower().endswith(".html"):
            save_path += ".html"

        success, err = ReportGenerator.export_report(self.last_result, save_path)
        if success:
            QMessageBox.information(
                self,
                "Export Complete",
                f"Validation report successfully exported to:\n{save_path}",
            )
        else:
            QMessageBox.critical(
                self,
                "Export Failed",
                f"Could not export report:\n{err}",
            )
