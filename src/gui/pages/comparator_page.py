"""JSON Comparator Page for dual configuration structural and value diffing."""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.settings import get_settings
from src.core.comparator import JSONComparator
from src.core.models import ComparisonResult, DiffItem, DiffType
from src.core.parser import JSONLoader
from src.core.reporter import ReportGenerator
from src.core.session_tracker import SessionTracker
from src.gui.components.file_selector import FileSelectorWidget
from src.gui.components.stat_card import StatCardWidget
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ComparatorPage(QWidget):
    """Page for comparing two JSON configurations with advanced filtering and ambiguity detection."""

    send_to_corrector = Signal(str, str)  # target_path, ref_path

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = get_settings()
        self.comparator = JSONComparator(default_matching_key=self.settings.default_matching_key)
        self.ref_file: str = ""
        self.target_file: str = ""
        self.last_result: ComparisonResult | None = None
        self._all_diffs: List[DiffItem] = []
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(14)

        # Header Section
        lbl_title = QLabel("JSON Comparator")
        lbl_title.setProperty("class", "PageTitle")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Compare structures and parameter values between Reference and Target configurations. "
            "Inspect key-aligned differences in a structured table or side-by-side code diff."
        )
        lbl_desc.setProperty("class", "PageSubtitle")
        layout.addWidget(lbl_desc)

        # Controls Bar (Matching Key Selection + Actions)
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(12)

        lbl_key = QLabel("Matching Key:")
        lbl_key.setStyleSheet("color: #CDD6F4; font-weight: 500;")
        controls_layout.addWidget(lbl_key)

        self.combo_key_preset = QComboBox()
        self.combo_key_preset.setMinimumWidth(140)
        self.combo_key_preset.addItems(["tagName", "id", "uuid", "key", "name", "registerId", "Custom..."])
        if self.settings.default_matching_key in ["tagName", "id", "uuid", "key", "name", "registerId"]:
            self.combo_key_preset.setCurrentText(self.settings.default_matching_key)
        self.combo_key_preset.currentTextChanged.connect(self._on_preset_key_changed)
        controls_layout.addWidget(self.combo_key_preset)

        self.txt_matching_key = QLineEdit(self.settings.default_matching_key)
        self.txt_matching_key.setPlaceholderText("Field identifier (e.g. tagName, uuid, id)")
        self.txt_matching_key.setFixedWidth(160)
        controls_layout.addWidget(self.txt_matching_key)

        controls_layout.addStretch()

        self.btn_export = QPushButton("Export Comparison...")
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

        self.btn_compare = QPushButton("Compare Configurations")
        self.btn_compare.setProperty("class", "PrimaryButton")
        self.btn_compare.setEnabled(False)
        self.btn_compare.clicked.connect(self._run_comparison)
        controls_layout.addWidget(self.btn_compare)

        layout.addLayout(controls_layout)

        # Two File Selectors Side-by-Side
        selectors_layout = QHBoxLayout()
        selectors_layout.setSpacing(16)

        self.selector_ref = FileSelectorWidget(
            title="Reference JSON (Baseline / Golden)",
            description="Select baseline configuration file to compare against",
        )
        self.selector_ref.file_selected.connect(self._on_ref_selected)
        selectors_layout.addWidget(self.selector_ref)

        self.selector_target = FileSelectorWidget(
            title="Target JSON (Candidate / Modified)",
            description="Select candidate configuration file containing changes",
        )
        self.selector_target.file_selected.connect(self._on_target_selected)
        selectors_layout.addWidget(self.selector_target)

        layout.addLayout(selectors_layout)

        # Summary Metric KPI Cards
        summary_layout = QHBoxLayout()
        summary_layout.setSpacing(12)

        self.card_total = StatCardWidget("Total Compared", "0", "#89B4FA")
        self.card_unchanged = StatCardWidget("Unchanged", "0", "#A6E3A1")
        self.card_modified = StatCardWidget("Modified", "0", "#F9E2AF")
        self.card_missing = StatCardWidget("Missing", "0", "#F38BA8")
        self.card_added = StatCardWidget("Added", "0", "#89DCEB")
        self.card_ambiguous = StatCardWidget("Ambiguous/Invalid", "0", "#CBA6F7")

        summary_layout.addWidget(self.card_total)
        summary_layout.addWidget(self.card_unchanged)
        summary_layout.addWidget(self.card_modified)
        summary_layout.addWidget(self.card_missing)
        summary_layout.addWidget(self.card_added)
        summary_layout.addWidget(self.card_ambiguous)
        layout.addLayout(summary_layout)

        # View Mode & Filter Toolbar
        toolbar_layout = QHBoxLayout()
        toolbar_layout.setSpacing(10)

        # View Switcher Buttons
        self.btn_view_table = QPushButton("Differences Table")
        self.btn_view_table.setProperty("class", "PrimaryButton")
        self.btn_view_table.clicked.connect(lambda: self._set_view_mode(0))
        toolbar_layout.addWidget(self.btn_view_table)

        self.btn_view_side = QPushButton("Side-by-Side Code Diff")
        self.btn_view_side.setProperty("class", "SecondaryButton")
        self.btn_view_side.clicked.connect(lambda: self._set_view_mode(1))
        toolbar_layout.addWidget(self.btn_view_side)

        toolbar_layout.addSpacing(16)

        lbl_filter = QLabel("Filter:")
        lbl_filter.setStyleSheet("color: #A6ADC8; font-weight: 500;")
        toolbar_layout.addWidget(lbl_filter)

        self.combo_filter = QComboBox()
        self.combo_filter.addItems([
            "All changes",
            "Show All (Including Unchanged)",
            "Modified fields",
            "Missing parameters",
            "Added parameters",
            "Unchanged parameters",
            "Invalid structures",
        ])
        self.combo_filter.currentIndexChanged.connect(self._apply_table_filters)
        toolbar_layout.addWidget(self.combo_filter)

        lbl_search = QLabel("Search:")
        lbl_search.setStyleSheet("color: #A6ADC8; font-weight: 500; margin-left: 8px;")
        toolbar_layout.addWidget(lbl_search)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Filter by TagName, Field, or Value...")
        self.txt_search.textChanged.connect(self._apply_table_filters)
        toolbar_layout.addWidget(self.txt_search)

        layout.addLayout(toolbar_layout)

        # Status Message
        self.lbl_status = QLabel("Select both Reference and Target configuration files to begin comparison.")
        self.lbl_status.setStyleSheet("color: #A6ADC8; font-size: 13px; padding: 2px 0;")
        layout.addWidget(self.lbl_status)

        # Stacked Views (0: Table View, 1: Side-by-Side Code Diff View)
        self.view_stack = QStackedWidget()

        # View 0: Table View
        self.table_diffs = QTableWidget()
        self.table_diffs.setColumnCount(5)
        self.table_diffs.setHorizontalHeaderLabels([
            "TagName",
            "Field",
            "Reference Value",
            "Target Value",
            "Difference Status",
        ])
        header = self.table_diffs.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table_diffs.setAlternatingRowColors(True)
        self.view_stack.addWidget(self.table_diffs)

        # View 1: Side-by-Side Visual Diff Splitter
        side_widget = QWidget()
        side_layout = QHBoxLayout(side_widget)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(12)

        ref_col = QVBoxLayout()
        lbl_ref_code = QLabel("Reference Configuration (Baseline)")
        lbl_ref_code.setStyleSheet("color: #A6E3A1; font-weight: bold; font-size: 12px;")
        ref_col.addWidget(lbl_ref_code)
        self.editor_ref = QPlainTextEdit()
        self.editor_ref.setReadOnly(True)
        self.editor_ref.setStyleSheet(
            "background-color: #11111B; color: #CDD6F4; font-family: Consolas, monospace; "
            "border: 1px solid #313244; border-radius: 6px; font-size: 12px;"
        )
        ref_col.addWidget(self.editor_ref)
        side_layout.addLayout(ref_col)

        tgt_col = QVBoxLayout()
        lbl_tgt_code = QLabel("Target Configuration (Candidate)")
        lbl_tgt_code.setStyleSheet("color: #89B4FA; font-weight: bold; font-size: 12px;")
        tgt_col.addWidget(lbl_tgt_code)
        self.editor_target = QPlainTextEdit()
        self.editor_target.setReadOnly(True)
        self.editor_target.setStyleSheet(
            "background-color: #11111B; color: #CDD6F4; font-family: Consolas, monospace; "
            "border: 1px solid #313244; border-radius: 6px; font-size: 12px;"
        )
        tgt_col.addWidget(self.editor_target)
        side_layout.addLayout(tgt_col)

        # Synchronize vertical scrolling
        self.editor_ref.verticalScrollBar().valueChanged.connect(self.editor_target.verticalScrollBar().setValue)
        self.editor_target.verticalScrollBar().valueChanged.connect(self.editor_ref.verticalScrollBar().setValue)

        self.view_stack.addWidget(side_widget)
        layout.addWidget(self.view_stack)

    def _set_view_mode(self, mode_idx: int) -> None:
        self.view_stack.setCurrentIndex(mode_idx)
        if mode_idx == 0:
            self.btn_view_table.setProperty("class", "PrimaryButton")
            self.btn_view_side.setProperty("class", "SecondaryButton")
        else:
            self.btn_view_table.setProperty("class", "SecondaryButton")
            self.btn_view_side.setProperty("class", "PrimaryButton")
        self.btn_view_table.style().unpolish(self.btn_view_table)
        self.btn_view_table.style().polish(self.btn_view_table)
        self.btn_view_side.style().unpolish(self.btn_view_side)
        self.btn_view_side.style().polish(self.btn_view_side)

    def _on_preset_key_changed(self, text: str) -> None:
        if text != "Custom...":
            self.txt_matching_key.setText(text)

    def _on_ref_selected(self, file_path: str) -> None:
        self.ref_file = file_path
        self._check_ready()

    def _on_target_selected(self, file_path: str) -> None:
        self.target_file = file_path
        self._check_ready()

    def _check_ready(self) -> None:
        ready = bool(self.ref_file and self.target_file)
        self.btn_compare.setEnabled(ready)
        self.btn_export.setEnabled(False)
        self.btn_fix.setEnabled(False)
        self.last_result = None
        self._all_diffs = []
        self._reset_metrics()

        if ready:
            self.lbl_status.setText("Both configurations loaded. Click 'Compare Configurations' to inspect diffs.")
            self.lbl_status.setStyleSheet("color: #89B4FA; font-weight: bold;")
        else:
            self.lbl_status.setText("Select both Reference and Target configuration files to begin comparison.")
            self.lbl_status.setStyleSheet("color: #A6ADC8;")

    def _reset_metrics(self) -> None:
        self.card_total.set_value("0")
        self.card_unchanged.set_value("0")
        self.card_modified.set_value("0")
        self.card_missing.set_value("0")
        self.card_added.set_value("0")
        self.card_ambiguous.set_value("0")
        self.table_diffs.setRowCount(0)
        self.editor_ref.clear()
        self.editor_target.clear()

    def _run_comparison(self) -> None:
        if not (self.ref_file and self.target_file):
            return

        matching_key = self.txt_matching_key.text().strip() or "tagName"
        logger.info("Comparing %s against %s using matching key '%s'", self.ref_file, self.target_file, matching_key)

        result: ComparisonResult = self.comparator.compare_files(
            ref_path=self.ref_file,
            target_path=self.target_file,
            matching_key=matching_key,
            include_unchanged=True,
        )

        self.last_result = result
        self._all_diffs = result.diffs

        # Update KPI Summary Cards
        self.card_total.set_value(result.total_compared)
        self.card_unchanged.set_value(result.unchanged_count)
        self.card_modified.set_value(result.modified_count)
        self.card_missing.set_value(result.missing_count)
        self.card_added.set_value(result.added_count)
        self.card_ambiguous.set_value(result.ambiguous_count + result.invalid_count)

        self.btn_export.setEnabled(True)
        self.btn_fix.setEnabled(result.changes_count > 0)

        # Update Side-by-side text
        self._populate_side_by_side()

        # Status text update
        if result.changes_count == 0:
            self.lbl_status.setText(
                f"IDENTICAL: All {result.total_compared} fields are identical between Reference and Target!"
            )
            self.lbl_status.setStyleSheet("color: #A6E3A1; font-weight: bold; font-size: 14px;")
        else:
            status_text = (
                f"Comparison Complete: {result.changes_count} difference(s) detected "
                f"({result.modified_count} Modified, {result.missing_count} Missing, {result.added_count} Added, "
                f"{result.ambiguous_count} Ambiguous, {result.invalid_count} Invalid)."
            )
            color = "#F9E2AF" if result.ambiguous_count == 0 and result.invalid_count == 0 else "#CBA6F7"
            self.lbl_status.setText(status_text)
            self.lbl_status.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 13px;")

        # Central session audit trail recording
        SessionTracker.get_instance().record_comparison(
            target_file=self.target_file,
            ref_file=self.ref_file,
            changes_count=result.changes_count,
            diff_summary=f"Mod: {result.modified_count}, Miss: {result.missing_count}, Add: {result.added_count}",
        )

        self._apply_table_filters()

    def _populate_side_by_side(self) -> None:
        """Load and display synchronized JSON formatted views."""
        ref_data, _, _ = JSONLoader.load_file(self.ref_file)
        tgt_data, _, _ = JSONLoader.load_file(self.target_file)

        ref_str = json.dumps(ref_data, indent=2, ensure_ascii=False) if ref_data is not None else "(Parse Error)"
        tgt_str = json.dumps(tgt_data, indent=2, ensure_ascii=False) if tgt_data is not None else "(Parse Error)"

        self.editor_ref.setPlainText(ref_str)
        self.editor_target.setPlainText(tgt_str)

    def _apply_table_filters(self) -> None:
        if not self._all_diffs:
            self.table_diffs.setRowCount(0)
            return

        filter_mode = self.combo_filter.currentText()
        query = self.txt_search.text().strip().lower()

        filtered_diffs: List[DiffItem] = []

        for d in self._all_diffs:
            if filter_mode == "All changes" and d.diff_type == DiffType.UNCHANGED:
                continue
            if filter_mode == "Modified fields" and d.diff_type != DiffType.MODIFIED:
                continue
            if filter_mode == "Missing parameters" and d.diff_type not in (DiffType.MISSING, DiffType.DELETED):
                continue
            if filter_mode == "Added parameters" and d.diff_type != DiffType.ADDED:
                continue
            if filter_mode == "Unchanged parameters" and d.diff_type != DiffType.UNCHANGED:
                continue
            if filter_mode == "Invalid structures" and d.diff_type not in (DiffType.INVALID, DiffType.AMBIGUOUS):
                continue

            if query:
                searchable = f"{d.tag_name} {d.field} {d.ref_value} {d.target_value} {d.diff_type.value} {d.details}".lower()
                if query not in searchable:
                    continue

            filtered_diffs.append(d)

        self._populate_table(filtered_diffs)

    def _populate_table(self, diffs: List[DiffItem]) -> None:
        self.table_diffs.setRowCount(len(diffs))

        for row, item in enumerate(diffs):
            # 1. TagName
            item_tag = QTableWidgetItem(item.tag_name)
            item_tag.setForeground(QColor("#89DCEB"))
            self.table_diffs.setItem(row, 0, item_tag)

            # 2. Field
            self.table_diffs.setItem(row, 1, QTableWidgetItem(item.field))

            # 3. Reference Value
            ref_str = "-" if item.ref_value is None else str(item.ref_value)
            item_ref = QTableWidgetItem(ref_str)
            item_ref.setForeground(QColor("#BAC2DE"))
            self.table_diffs.setItem(row, 2, item_ref)

            # 4. Target Value
            tgt_str = "-" if item.target_value is None else str(item.target_value)
            item_tgt = QTableWidgetItem(tgt_str)
            if item.diff_type == DiffType.MODIFIED:
                item_tgt.setForeground(QColor("#F9E2AF"))
            elif item.diff_type == DiffType.ADDED:
                item_tgt.setForeground(QColor("#89DCEB"))
            elif item.diff_type in (DiffType.MISSING, DiffType.DELETED):
                item_tgt.setForeground(QColor("#F38BA8"))
            elif item.diff_type in (DiffType.INVALID, DiffType.AMBIGUOUS):
                item_tgt.setForeground(QColor("#CBA6F7"))
            else:
                item_tgt.setForeground(QColor("#A6E3A1"))
            self.table_diffs.setItem(row, 3, item_tgt)

            # 5. Difference Status Badge
            item_status = QTableWidgetItem(f"  {item.diff_type.value}  ")
            if item.diff_type == DiffType.UNCHANGED:
                item_status.setForeground(QColor("#A6E3A1"))
            elif item.diff_type == DiffType.MODIFIED:
                item_status.setForeground(QColor("#F9E2AF"))
            elif item.diff_type in (DiffType.MISSING, DiffType.DELETED):
                item_status.setForeground(QColor("#F38BA8"))
            elif item.diff_type == DiffType.ADDED:
                item_status.setForeground(QColor("#89DCEB"))
            elif item.diff_type in (DiffType.INVALID, DiffType.AMBIGUOUS):
                item_status.setForeground(QColor("#CBA6F7"))
            item_status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table_diffs.setItem(row, 4, item_status)

    def _send_to_corrector(self) -> None:
        if self.target_file and self.ref_file:
            self.send_to_corrector.emit(self.target_file, self.ref_file)

    def _export_results(self) -> None:
        if not self.last_result:
            return

        stem = Path(self.target_file).stem if self.target_file else "comparison_report"
        default_name = f"{stem}_comparison.html"

        save_path, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Comparison Results",
            default_name,
            "HTML Report (*.html);;CSV Spreadsheet (*.csv);;JSON Data (*.json)",
        )
        if not save_path:
            return

        if "CSV" in selected_filter and not save_path.lower().endswith(".csv"):
            save_path += ".csv"
        elif "JSON" in selected_filter and not save_path.lower().endswith(".json"):
            save_path += ".json"
        elif "HTML" in selected_filter and not save_path.lower().endswith(".html"):
            save_path += ".html"

        success, err = ReportGenerator.export_comparison_report(self.last_result, save_path)
        if success:
            QMessageBox.information(
                self,
                "Export Complete",
                f"Comparison report successfully exported to:\n{save_path}",
            )
        else:
            QMessageBox.critical(self, "Export Failed", f"Could not export report:\n{err}")
