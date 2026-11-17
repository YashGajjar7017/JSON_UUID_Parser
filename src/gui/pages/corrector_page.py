"""Auto-Corrector Page for reviewing, selecting, and executing safe JSON repairs.

Supports:
- Mode 1: Rule-Based Correction
- Mode 2: Reference-Based Correction
- Individual correction item selection/rejection
- Live JSON preview before applying
- Non-destructive save to new file (default)
- Safe overwrite with automatic timestamped backup (.bak)
- Audit report export (HTML, CSV, JSON)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.core.corrector import JSONCorrector
from src.core.models import CorrectionItem, CorrectionPlan, CorrectionReport
from src.core.parser import JSONLoader
from src.core.profile_manager import ProfileManager
from src.core.reporter import ReportGenerator
from src.core.session_tracker import SessionTracker
from src.gui.components.file_selector import FileSelectorWidget
from src.utils.logger import get_logger

logger = get_logger(__name__)


class JSONPreviewDialog(QDialog):
    """Modal dialog displaying formatted JSON preview before applying or saving."""

    def __init__(self, json_text: str, title: str = "Preview Corrected JSON", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(800, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        lbl = QLabel("Inspect proposed corrected configuration:")
        lbl.setStyleSheet("color: #CDD6F4; font-weight: bold; font-size: 14px;")
        layout.addWidget(lbl)

        self.editor = QPlainTextEdit()
        self.editor.setReadOnly(True)
        self.editor.setPlainText(json_text)
        self.editor.setStyleSheet(
            "background-color: #11111B; color: #CDD6F4; font-family: Consolas, monospace; "
            "border: 1px solid #313244; border-radius: 6px; font-size: 13px;"
        )
        layout.addWidget(self.editor)

        btn_bar = QHBoxLayout()
        btn_bar.addStretch()

        btn_copy = QPushButton("Copy to Clipboard")
        btn_copy.setProperty("class", "SecondaryButton")
        btn_copy.clicked.connect(self._copy_clipboard)
        btn_bar.addWidget(btn_copy)

        btn_close = QPushButton("Close")
        btn_close.setProperty("class", "PrimaryButton")
        btn_close.clicked.connect(self.accept)
        btn_bar.addWidget(btn_close)

        layout.addLayout(btn_bar)

    def _copy_clipboard(self) -> None:
        self.editor.selectAll()
        self.editor.copy()
        QMessageBox.information(self, "Copied", "Corrected JSON copied to clipboard.")


class CorrectorPage(QWidget):
    """Unified Auto-Corrector page with Rule-Based and Reference-Based modes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.corrector = JSONCorrector()
        self.profile_mgr = ProfileManager()

        self.target_file: str = ""
        self.ref_file: str = ""
        self.target_encoding: str = "utf-8"
        self.target_data: Any = None
        self.active_plan: CorrectionPlan | None = None
        self.latest_report: CorrectionReport | None = None

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(14)

        # Header
        lbl_title = QLabel("Automatic Correction Engine")
        lbl_title.setProperty("class", "PageTitle")
        layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Safely resolve structural irregularities, convert numeric strings, restore missing fields from "
            "trusted defaults or reference files, and repair data types. Never overwrites without confirmation."
        )
        lbl_desc.setProperty("class", "PageSubtitle")
        layout.addWidget(lbl_desc)

        # Mode Selection Tabs
        self.tab_modes = QTabWidget()
        self.tab_modes.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #313244;
                border-radius: 8px;
                background-color: #181825;
                padding: 12px;
            }
            QTabBar::tab {
                background: #1E1E2E;
                color: #A6ADC8;
                padding: 10px 24px;
                margin-right: 4px;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background: #313244;
                color: #89B4FA;
                border-bottom: 2px solid #89B4FA;
            }
        """)

        # Tab 1: Mode 1 - Rule-Based Correction
        self.tab_rule_based = self._build_rule_based_tab()
        self.tab_modes.addTab(self.tab_rule_based, "Mode 1: Rule-Based Correction")

        # Tab 2: Mode 2 - Reference-Based Correction
        self.tab_ref_based = self._build_ref_based_tab()
        self.tab_modes.addTab(self.tab_ref_based, "Mode 2: Reference-Based Correction")

        self.tab_modes.currentChanged.connect(self._on_mode_changed)
        layout.addWidget(self.tab_modes)

        # Status and Filter Toolbar
        status_bar_layout = QHBoxLayout()
        self.lbl_status = QLabel("Select a target file to analyze and preview corrections.")
        self.lbl_status.setStyleSheet("color: #A6ADC8; font-size: 13px; font-weight: 500;")
        status_bar_layout.addWidget(self.lbl_status, stretch=2)

        # Selection Helpers
        self.btn_select_all = QPushButton("Select All")
        self.btn_select_all.setProperty("class", "SecondaryButton")
        self.btn_select_all.clicked.connect(lambda: self._set_all_selected(True))
        self.btn_select_all.setEnabled(False)
        status_bar_layout.addWidget(self.btn_select_all)

        self.btn_deselect_all = QPushButton("Deselect All")
        self.btn_deselect_all.setProperty("class", "SecondaryButton")
        self.btn_deselect_all.clicked.connect(lambda: self._set_all_selected(False))
        self.btn_deselect_all.setEnabled(False)
        status_bar_layout.addWidget(self.btn_deselect_all)

        # Action Filter
        self.cmb_filter = QComboBox()
        self.cmb_filter.addItems(["All Actions", "Type Coercions", "Restorations", "Whitespace", "Removals"])
        self.cmb_filter.setStyleSheet(
            "background-color: #1E1E2E; color: #CDD6F4; border: 1px solid #313244; "
            "border-radius: 4px; padding: 4px 8px;"
        )
        self.cmb_filter.currentTextChanged.connect(self._filter_table)
        status_bar_layout.addWidget(self.cmb_filter)

        layout.addLayout(status_bar_layout)

        # Unresolved Issues Warning Box (Hidden by default)
        self.frame_unresolved = QFrame()
        self.frame_unresolved.setStyleSheet(
            "background-color: #2b1f24; border: 1px solid #F38BA8; border-radius: 6px; padding: 10px;"
        )
        self.layout_unresolved = QVBoxLayout(self.frame_unresolved)
        self.layout_unresolved.setContentsMargins(8, 8, 8, 8)
        self.lbl_unresolved_title = QLabel("⚠️ Unresolved Issues & Safety Safeguards (Not Auto-Corrected):")
        self.lbl_unresolved_title.setStyleSheet("color: #F38BA8; font-weight: bold; font-size: 13px;")
        self.layout_unresolved.addWidget(self.lbl_unresolved_title)
        self.lbl_unresolved_text = QLabel()
        self.lbl_unresolved_text.setStyleSheet("color: #FAB387; font-size: 12px;")
        self.lbl_unresolved_text.setWordWrap(True)
        self.layout_unresolved.addWidget(self.lbl_unresolved_text)
        self.frame_unresolved.setVisible(False)
        layout.addWidget(self.frame_unresolved)

        # Proposed Corrections Table
        self.table_plan = QTableWidget()
        self.table_plan.setColumnCount(7)
        self.table_plan.setHorizontalHeaderLabels([
            "Apply",
            "Action",
            "Key Path / Parameter",
            "Original Value",
            "Proposed Value",
            "Reason & Rule",
            "Safety",
        ])
        self.table_plan.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_plan.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_plan.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.table_plan.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table_plan.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table_plan.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.table_plan.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.table_plan.itemChanged.connect(self._on_table_item_changed)
        layout.addWidget(self.table_plan)

        # Bottom Actions Bar
        actions_bar = QHBoxLayout()
        actions_bar.setSpacing(12)

        self.btn_preview_json = QPushButton("Preview Corrected JSON...")
        self.btn_preview_json.setProperty("class", "SecondaryButton")
        self.btn_preview_json.setEnabled(False)
        self.btn_preview_json.clicked.connect(self._preview_json)
        actions_bar.addWidget(self.btn_preview_json)

        self.btn_save_copy = QPushButton("Save Corrected Copy...")
        self.btn_save_copy.setProperty("class", "PrimaryButton")
        self.btn_save_copy.setStyleSheet(
            "background-color: #A6E3A1; color: #11111B; font-weight: bold; padding: 8px 16px;"
        )
        self.btn_save_copy.setEnabled(False)
        self.btn_save_copy.clicked.connect(self._save_corrected_copy)
        actions_bar.addWidget(self.btn_save_copy)

        self.btn_overwrite = QPushButton("Overwrite Target File (with Backup)...")
        self.btn_overwrite.setProperty("class", "SecondaryButton")
        self.btn_overwrite.setStyleSheet(
            "background-color: #F38BA8; color: #11111B; font-weight: bold; padding: 8px 16px;"
        )
        self.btn_overwrite.setEnabled(False)
        self.btn_overwrite.clicked.connect(self._overwrite_target_file)
        actions_bar.addWidget(self.btn_overwrite)

        self.btn_export_report = QPushButton("Export Correction Report...")
        self.btn_export_report.setProperty("class", "SecondaryButton")
        self.btn_export_report.setEnabled(False)
        self.btn_export_report.clicked.connect(self._export_report)
        actions_bar.addWidget(self.btn_export_report)

        actions_bar.addStretch()
        layout.addLayout(actions_bar)

    def load_target(self, path: str) -> None:
        """Pre-load a target file for Mode 1 Rule-Based correction."""
        self.tab_modes.setCurrentIndex(0)
        self.selector_target_rule.set_file_path(path)
        self._generate_rule_plan()

    def load_comparison(self, target_path: str, ref_path: str) -> None:
        """Pre-load target and reference files for Mode 2 Reference-Based correction."""
        self.tab_modes.setCurrentIndex(1)
        self.selector_target_ref.set_file_path(target_path)
        self.selector_ref.set_file_path(ref_path)
        self._generate_ref_plan()

    # -------------------------------------------------------------------------
    # Mode Tab Construction
    # -------------------------------------------------------------------------

    def _build_rule_based_tab(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(16)

        # Left: Target File Selector
        self.selector_target_rule = FileSelectorWidget(
            title="Target File to Correct",
            description="Select JSON file to analyze against validation rules",
        )
        self.selector_target_rule.file_selected.connect(self._on_rule_target_selected)
        layout.addWidget(self.selector_target_rule, stretch=1)

        # Right: Configured Rules Options
        config_frame = QFrame()
        config_frame.setStyleSheet("background-color: #1E1E2E; border-radius: 6px; padding: 10px;")
        config_layout = QVBoxLayout(config_frame)
        config_layout.setSpacing(8)

        lbl_profile = QLabel("Configured Validation Profile:")
        lbl_profile.setStyleSheet("color: #BAC2DE; font-weight: bold;")
        config_layout.addWidget(lbl_profile)

        self.cmb_profiles = QComboBox()
        self.cmb_profiles.setStyleSheet(
            "background-color: #11111B; color: #CDD6F4; border: 1px solid #313244; "
            "border-radius: 4px; padding: 6px 10px;"
        )
        self._refresh_profiles()
        config_layout.addWidget(self.cmb_profiles)

        lbl_options = QLabel("Permitted Automatic Corrections:")
        lbl_options.setStyleSheet("color: #BAC2DE; font-weight: bold; margin-top: 6px;")
        config_layout.addWidget(lbl_options)

        self.chk_num_strings = QCheckBox("Convert numeric strings into integers when permitted")
        self.chk_num_strings.setChecked(True)
        config_layout.addWidget(self.chk_num_strings)

        self.chk_types = QCheckBox("Correct values when expected type conversion is unambiguous")
        self.chk_types.setChecked(True)
        config_layout.addWidget(self.chk_types)

        self.chk_defaults = QCheckBox("Restore missing fields only when a trusted default is configured")
        self.chk_defaults.setChecked(True)
        config_layout.addWidget(self.chk_defaults)

        self.chk_whitespace = QCheckBox("Trim unnecessary leading/trailing string whitespace")
        self.chk_whitespace.setChecked(True)
        config_layout.addWidget(self.chk_whitespace)

        self.chk_normalize = QCheckBox("Normalize JSON formatting (indentation & layout)")
        self.chk_normalize.setChecked(True)
        config_layout.addWidget(self.chk_normalize)

        config_layout.addStretch()

        self.btn_analyze_rule = QPushButton("Analyze & Preview Rule-Based Plan")
        self.btn_analyze_rule.setProperty("class", "PrimaryButton")
        self.btn_analyze_rule.setEnabled(False)
        self.btn_analyze_rule.clicked.connect(self._generate_rule_plan)
        config_layout.addWidget(self.btn_analyze_rule)

        layout.addWidget(config_frame, stretch=1)
        return widget

    def _build_ref_based_tab(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(16)

        # Left: Target File Selector
        self.selector_target_ref = FileSelectorWidget(
            title="Modified / Target JSON",
            description="Select modified JSON configuration requiring restorations",
        )
        self.selector_target_ref.file_selected.connect(self._on_ref_target_selected)
        layout.addWidget(self.selector_target_ref, stretch=1)

        # Middle: Reference File Selector
        self.selector_ref = FileSelectorWidget(
            title="Original / Reference JSON",
            description="Select trusted reference configuration",
        )
        self.selector_ref.file_selected.connect(self._on_ref_selected)
        layout.addWidget(self.selector_ref, stretch=1)

        # Right: Reference Matching Controls
        config_frame = QFrame()
        config_frame.setStyleSheet("background-color: #1E1E2E; border-radius: 6px; padding: 10px;")
        config_layout = QVBoxLayout(config_frame)
        config_layout.setSpacing(8)

        lbl_key = QLabel("Alignment Matching Key:")
        lbl_key.setStyleSheet("color: #BAC2DE; font-weight: bold;")
        config_layout.addWidget(lbl_key)

        self.cmb_matching_key = QComboBox()
        self.cmb_matching_key.setEditable(True)
        self.cmb_matching_key.addItems(["tagName", "id", "name", "key"])
        self.cmb_matching_key.setStyleSheet(
            "background-color: #11111B; color: #CDD6F4; border: 1px solid #313244; "
            "border-radius: 4px; padding: 6px 10px;"
        )
        config_layout.addWidget(self.cmb_matching_key)

        lbl_ref_options = QLabel("Restoration Scope:")
        lbl_ref_options.setStyleSheet("color: #BAC2DE; font-weight: bold; margin-top: 6px;")
        config_layout.addWidget(lbl_ref_options)

        self.chk_restore_missing = QCheckBox("Restore missing fields from reference")
        self.chk_restore_missing.setChecked(True)
        config_layout.addWidget(self.chk_restore_missing)

        self.chk_restore_modified = QCheckBox("Restore modified values from reference")
        self.chk_restore_modified.setChecked(True)
        config_layout.addWidget(self.chk_restore_modified)

        self.chk_recover_deleted = QCheckBox("Recover deleted parameter objects")
        self.chk_recover_deleted.setChecked(True)
        config_layout.addWidget(self.chk_recover_deleted)

        self.chk_correct_types = QCheckBox("Correct data types using reference values")
        self.chk_correct_types.setChecked(True)
        config_layout.addWidget(self.chk_correct_types)

        self.chk_remove_unwanted = QCheckBox("Remove unwanted fields/objects (Explicit selection)")
        self.chk_remove_unwanted.setChecked(False)
        config_layout.addWidget(self.chk_remove_unwanted)

        config_layout.addStretch()

        self.btn_analyze_ref = QPushButton("Compare & Preview Reference Plan")
        self.btn_analyze_ref.setProperty("class", "PrimaryButton")
        self.btn_analyze_ref.setEnabled(False)
        self.btn_analyze_ref.clicked.connect(self._generate_ref_plan)
        config_layout.addWidget(self.btn_analyze_ref)

        layout.addWidget(config_frame, stretch=1)
        return widget

    def _refresh_profiles(self) -> None:
        profiles = self.profile_mgr.list_profiles()
        self.cmb_profiles.clear()
        for p in profiles:
            self.cmb_profiles.addItem(p)
        if "solar_inverter_profile.json" in profiles:
            self.cmb_profiles.setCurrentText("solar_inverter_profile.json")

    # -------------------------------------------------------------------------
    # Event Handlers
    # -------------------------------------------------------------------------

    def _on_mode_changed(self, index: int) -> None:
        self.active_plan = None
        self.table_plan.setRowCount(0)
        self.frame_unresolved.setVisible(False)
        self.btn_preview_json.setEnabled(False)
        self.btn_save_copy.setEnabled(False)
        self.btn_overwrite.setEnabled(False)
        self.btn_export_report.setEnabled(False)
        self.btn_select_all.setEnabled(False)
        self.btn_deselect_all.setEnabled(False)
        self.lbl_status.setText("Select files to analyze and preview corrections.")
        self.lbl_status.setStyleSheet("color: #A6ADC8;")

    def _on_rule_target_selected(self, path: str) -> None:
        self.target_file = path
        self.btn_analyze_rule.setEnabled(bool(path))
        self.active_plan = None
        self.table_plan.setRowCount(0)
        self.frame_unresolved.setVisible(False)
        if path:
            self.lbl_status.setText(f"Target selected: {Path(path).name}. Ready to analyze rules.")
            self.lbl_status.setStyleSheet("color: #89B4FA;")
        else:
            self.lbl_status.setText("Select a target file to analyze.")
            self.lbl_status.setStyleSheet("color: #A6ADC8;")

    def _on_ref_target_selected(self, path: str) -> None:
        self.target_file = path
        self._check_ref_mode_ready()

    def _on_ref_selected(self, path: str) -> None:
        self.ref_file = path
        self._check_ref_mode_ready()

    def _check_ref_mode_ready(self) -> None:
        ready = bool(self.target_file and self.ref_file)
        self.btn_analyze_ref.setEnabled(ready)
        if ready:
            self.lbl_status.setText("Target and reference files loaded. Ready to compare and preview.")
            self.lbl_status.setStyleSheet("color: #89B4FA;")

    # -------------------------------------------------------------------------
    # Plan Generation
    # -------------------------------------------------------------------------

    def _generate_rule_plan(self) -> None:
        if not self.target_file:
            return

        # Load file with encoding preservation check
        data, _, enc, err = JSONLoader.load_file_with_encoding(self.target_file)
        if err:
            QMessageBox.critical(
                self,
                "Syntax Error Detected",
                f"Cannot perform safe rule-based auto-correction on '{Path(self.target_file).name}':\n\n"
                f"{err.message}\n(Line {err.line}, Column {err.column})\n\n"
                "Critical Safety Requirement:\n"
                "Automatic repair will NOT guess corrections for invalid JSON syntax when structure cannot be determined safely."
            )
            return

        self.target_data = data
        self.target_encoding = enc

        # Load Profile
        selected_profile = self.cmb_profiles.currentText()
        profile_data = {}
        try:
            profile_data = self.profile_mgr.load_profile(selected_profile)
        except Exception as p_err:
            logger.warning("Could not load profile %s: %s", selected_profile, p_err)

        options = {
            "coerce_numeric_strings": self.chk_num_strings.isChecked(),
            "coerce_unambiguous_types": self.chk_types.isChecked(),
            "restore_trusted_defaults": self.chk_defaults.isChecked(),
            "trim_whitespace": self.chk_whitespace.isChecked(),
            "normalize_formatting": self.chk_normalize.isChecked(),
        }

        self.active_plan = self.corrector.build_rule_based_plan(
            target_data=self.target_data,
            profile_data=profile_data,
            file_path=self.target_file,
            options=options,
        )
        self.active_plan.encoding = self.target_encoding

        self._populate_plan_table()

    def _generate_ref_plan(self) -> None:
        if not self.target_file or not self.ref_file:
            return

        target_data, _, enc, tgt_err = JSONLoader.load_file_with_encoding(self.target_file)
        if tgt_err:
            QMessageBox.critical(
                self,
                "Target Parse Error",
                f"Target file has syntax error and cannot be safely corrected:\n\n{tgt_err.message}"
            )
            return

        ref_data, _, _, ref_err = JSONLoader.load_file_with_encoding(self.ref_file)
        if ref_err:
            QMessageBox.critical(
                self,
                "Reference Parse Error",
                f"Reference file has syntax error and cannot be used as trusted baseline:\n\n{ref_err.message}"
            )
            return

        self.target_data = target_data
        self.target_encoding = enc
        matching_key = self.cmb_matching_key.currentText().strip() or "tagName"

        options = {
            "restore_missing_fields": self.chk_restore_missing.isChecked(),
            "restore_modified_values": self.chk_restore_modified.isChecked(),
            "recover_deleted_objects": self.chk_recover_deleted.isChecked(),
            "remove_unwanted_fields": self.chk_remove_unwanted.isChecked(),
            "correct_data_types": self.chk_correct_types.isChecked(),
        }

        self.active_plan = self.corrector.build_reference_based_plan(
            target_data=self.target_data,
            reference_data=ref_data,
            matching_key=matching_key,
            file_path=self.target_file,
            ref_path=self.ref_file,
            options=options,
        )
        self.active_plan.encoding = self.target_encoding

        self._populate_plan_table()

    def _populate_plan_table(self) -> None:
        if not self.active_plan:
            return

        items = self.active_plan.items
        unresolved = self.active_plan.unresolved_issues

        # Handle Unresolved Issues Banner
        if unresolved:
            self.frame_unresolved.setVisible(True)
            self.lbl_unresolved_text.setText("\n".join(f"• {issue}" for issue in unresolved))
        else:
            self.frame_unresolved.setVisible(False)

        # Block signals during table build to avoid recursive callbacks
        self.table_plan.blockSignals(True)
        self.table_plan.setRowCount(len(items))

        for row, item in enumerate(items):
            # Column 0: Checkbox for selection
            chk_item = QTableWidgetItem()
            chk_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            chk_item.setCheckState(Qt.CheckState.Checked if item.selected else Qt.CheckState.Unchecked)
            self.table_plan.setItem(row, 0, chk_item)

            # Column 1: Action Badge
            act_item = QTableWidgetItem(item.action)
            act_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table_plan.setItem(row, 1, act_item)

            # Column 2: Key Path / Tag
            path_display = item.path
            if item.tag_name and item.tag_name != "-":
                path_display = f"{item.path} ({item.tag_name})"
            p_item = QTableWidgetItem(path_display)
            p_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table_plan.setItem(row, 2, p_item)

            # Column 3: Original Value
            orig_str = json.dumps(item.original_value) if item.original_value is not None else "<missing>"
            orig_item = QTableWidgetItem(f"{orig_str} [{item.original_type}]")
            orig_item.setForeground(Qt.GlobalColor.red)
            orig_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table_plan.setItem(row, 3, orig_item)

            # Column 4: Proposed Value
            corr_str = json.dumps(item.corrected_value) if item.corrected_value is not None else "<delete>"
            corr_item = QTableWidgetItem(f"{corr_str} [{item.corrected_type}]")
            corr_item.setForeground(Qt.GlobalColor.green)
            corr_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table_plan.setItem(row, 4, corr_item)

            # Column 5: Reason
            r_item = QTableWidgetItem(item.reason)
            r_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table_plan.setItem(row, 5, r_item)

            # Column 6: Safety
            safety_str = "SAFE" if item.is_safe else "REVIEW"
            s_item = QTableWidgetItem(safety_str)
            s_item.setForeground(Qt.GlobalColor.green if item.is_safe else Qt.GlobalColor.yellow)
            s_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table_plan.setItem(row, 6, s_item)

        self.table_plan.blockSignals(False)

        selected_count = sum(1 for it in items if it.selected)
        has_items = len(items) > 0

        self.btn_select_all.setEnabled(has_items)
        self.btn_deselect_all.setEnabled(has_items)
        self.btn_preview_json.setEnabled(has_items)
        self.btn_save_copy.setEnabled(selected_count > 0)
        self.btn_overwrite.setEnabled(selected_count > 0)

        if not has_items and not unresolved:
            self.lbl_status.setText("Document is completely compliant! No corrections needed.")
            self.lbl_status.setStyleSheet("color: #A6E3A1; font-weight: bold; font-size: 14px;")
        elif not has_items and unresolved:
            self.lbl_status.setText("No automated corrections identified. Manual review required for unresolved issues.")
            self.lbl_status.setStyleSheet("color: #F38BA8; font-weight: bold; font-size: 14px;")
        else:
            self.lbl_status.setText(
                f"Plan generated: {len(items)} proposed correction(s) ({selected_count} selected). "
                f"Original encoding: {self.target_encoding}."
            )
            self.lbl_status.setStyleSheet("color: #F9E2AF; font-weight: bold; font-size: 14px;")

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 0 and self.active_plan:
            row = item.row()
            if 0 <= row < len(self.active_plan.items):
                is_selected = (item.checkState() == Qt.CheckState.Checked)
                self.active_plan.items[row].selected = is_selected

                selected_count = sum(1 for it in self.active_plan.items if it.selected)
                self.btn_save_copy.setEnabled(selected_count > 0)
                self.btn_overwrite.setEnabled(selected_count > 0)
                self.lbl_status.setText(
                    f"{len(self.active_plan.items)} proposed correction(s) ({selected_count} selected)."
                )

    def _set_all_selected(self, select: bool) -> None:
        if not self.active_plan:
            return
        self.table_plan.blockSignals(True)
        for row in range(self.table_plan.rowCount()):
            chk_item = self.table_plan.item(row, 0)
            if chk_item:
                chk_item.setCheckState(Qt.CheckState.Checked if select else Qt.CheckState.Unchecked)
            if row < len(self.active_plan.items):
                self.active_plan.items[row].selected = select
        self.table_plan.blockSignals(False)

        selected_count = sum(1 for it in self.active_plan.items if it.selected)
        self.btn_save_copy.setEnabled(selected_count > 0)
        self.btn_overwrite.setEnabled(selected_count > 0)
        self.lbl_status.setText(
            f"{len(self.active_plan.items)} proposed correction(s) ({selected_count} selected)."
        )

    def _filter_table(self, filter_text: str) -> None:
        for row in range(self.table_plan.rowCount()):
            act_item = self.table_plan.item(row, 1)
            if not act_item:
                continue
            act = act_item.text()
            show = True
            if filter_text == "Type Coercions":
                show = act in ("COERCE_TYPE", "CORRECT_DATA_TYPE")
            elif filter_text == "Restorations":
                show = "RESTORE" in act or "RECOVER" in act
            elif filter_text == "Whitespace":
                show = "WHITESPACE" in act or "NORMALIZE" in act
            elif filter_text == "Removals":
                show = "REMOVE" in act

            self.table_plan.setRowHidden(row, not show)

    # -------------------------------------------------------------------------
    # Safety & File Operations
    # -------------------------------------------------------------------------

    def _preview_json(self) -> None:
        if not self.active_plan or not self.target_data:
            return

        corrected_data, formatted_json, _, err = self.corrector.apply_plan(
            original_data=self.target_data,
            plan=self.active_plan,
            save_path=None,
        )
        if err:
            QMessageBox.critical(self, "Preview Error", f"Cannot preview corrected JSON:\n{err}")
            return

        dialog = JSONPreviewDialog(formatted_json, title="Corrected JSON Preview", parent=self)
        dialog.exec()

    def _save_corrected_copy(self) -> None:
        if not self.active_plan or not self.target_data:
            return

        selected_items = self.active_plan.selected_items
        if not selected_items:
            QMessageBox.warning(self, "No Corrections Selected", "Please select at least one correction to apply.")
            return

        target_p = Path(self.target_file)
        suggested_name = str(target_p.with_name(f"{target_p.stem}_corrected{target_p.suffix}"))

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Corrected JSON Copy",
            suggested_name,
            "JSON Files (*.json);;All Files (*.*)",
        )
        if not save_path:
            return

        # Confirm non-destructive write dialog
        reply = QMessageBox.question(
            self,
            "Confirm Save Corrected Copy",
            f"Ready to save corrected copy:\n\n"
            f"Destination: {save_path}\n"
            f"Applied corrections: {len(selected_items)}\n"
            f"Encoding: {self.target_encoding}\n\n"
            "Critical Safety Guarantee: The original file will NOT be modified.\n\n"
            "Proceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        _, _, report, err = self.corrector.apply_plan(
            original_data=self.target_data,
            plan=self.active_plan,
            save_path=save_path,
            overwrite=False,
            encoding=self.target_encoding,
        )

        if err:
            QMessageBox.critical(self, "Save Failed", f"Failed to save corrected file:\n{err}")
            return

        self.latest_report = report
        self.btn_export_report.setEnabled(True)

        SessionTracker.get_instance().record_correction(
            file_path=self.target_file,
            applied_count=len(report.applied_corrections),
            mode=self.active_plan.mode,
            backup_path=None,
        )

        QMessageBox.information(
            self,
            "File Saved Successfully",
            f"Corrected configuration successfully written to:\n{save_path}\n\n"
            f"Applied {len(report.applied_corrections)} corrections.\n"
            f"Original file was safely preserved intact.",
        )
        self.lbl_status.setText(f"Success! Corrected copy saved to {Path(save_path).name}.")
        self.lbl_status.setStyleSheet("color: #A6E3A1; font-weight: bold;")

    def _overwrite_target_file(self) -> None:
        if not self.active_plan or not self.target_data:
            return

        selected_items = self.active_plan.selected_items
        if not selected_items:
            QMessageBox.warning(self, "No Corrections Selected", "Please select at least one correction to apply.")
            return

        # Explicit Safety Warning Dialog
        warning_msg = (
            "CRITICAL SAFETY WARNING:\n\n"
            f"You are choosing to OVERWRITE the original configuration file:\n"
            f"{self.target_file}\n\n"
            f"• An automatic timestamped backup (.bak) of the original file will be created.\n"
            f"• {len(selected_items)} corrections will be applied.\n"
            f"• Preserved encoding: {self.target_encoding}\n\n"
            "Are you absolutely certain you want to overwrite this file?"
        )
        reply = QMessageBox.warning(
            self,
            "Confirm Overwrite with Automatic Backup",
            warning_msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        _, _, report, err = self.corrector.apply_plan(
            original_data=self.target_data,
            plan=self.active_plan,
            save_path=self.target_file,
            overwrite=True,
            encoding=self.target_encoding,
        )

        if err:
            QMessageBox.critical(self, "Overwrite Failed", f"Failed to safely overwrite file:\n{err}")
            return

        self.latest_report = report
        self.btn_export_report.setEnabled(True)

        SessionTracker.get_instance().record_correction(
            file_path=self.target_file,
            applied_count=len(report.applied_corrections),
            mode=self.active_plan.mode,
            backup_path=report.backup_file,
        )

        info_msg = (
            f"File successfully updated!\n\n"
            f"Target: {self.target_file}\n"
            f"Backup created at: {report.backup_file}\n\n"
            f"Applied {len(report.applied_corrections)} corrections."
        )
        QMessageBox.information(self, "Overwrite Successful", info_msg)
        self.lbl_status.setText(f"File updated. Backup created: {Path(report.backup_file or '').name}.")
        self.lbl_status.setStyleSheet("color: #A6E3A1; font-weight: bold;")

    def _export_report(self) -> None:
        if not self.latest_report:
            QMessageBox.warning(self, "No Report Available", "Apply corrections before exporting an audit report.")
            return

        target_stem = Path(self.target_file).stem if self.target_file else "config"
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Correction Audit Report",
            f"{target_stem}_correction_report.html",
            "HTML Report (*.html);;CSV File (*.csv);;JSON Summary (*.json)",
        )
        if not save_path:
            return

        success, err = ReportGenerator.export_correction_report(self.latest_report, save_path)
        if success:
            QMessageBox.information(
                self,
                "Report Exported",
                f"Correction audit report successfully saved to:\n{save_path}"
            )
        else:
            QMessageBox.critical(self, "Export Failed", f"Failed to export report:\n{err}")
