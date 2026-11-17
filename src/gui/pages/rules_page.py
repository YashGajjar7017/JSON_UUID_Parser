"""Validation Rules and Profiles management page with an intuitive visual form editor and schema view."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from config.settings import PROFILES_DIR
from src.core.profile_manager import ProfileManager
from src.utils.logger import get_logger

logger = get_logger(__name__)


class RulesPage(QWidget):
    """Page for creating, viewing, editing, deleting, importing, and exporting validation rule profiles."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.profile_mgr = ProfileManager()
        self.current_profile_name: str = ""
        self.current_profile_data: Dict[str, Any] = {}
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(14)

        # Header Section
        lbl_title = QLabel("Validation Rules & Profiles")
        lbl_title.setProperty("class", "PageTitle")
        main_layout.addWidget(lbl_title)

        lbl_desc = QLabel(
            "Manage validation schemas, required fields, data types, and trusted defaults. "
            "Use the visual form editor or the advanced JSON view. No programming knowledge required."
        )
        lbl_desc.setProperty("class", "PageSubtitle")
        main_layout.addWidget(lbl_desc)

        # Split Layout: Left Profile List & Actions, Right Editor
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)

        # Left Column: Profile Manager Panel
        left_frame = QFrame()
        left_frame.setStyleSheet("background-color: #1E1E2E; border: 1px solid #313244; border-radius: 8px;")
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(14, 14, 14, 14)
        left_layout.setSpacing(10)

        lbl_profiles = QLabel("AVAILABLE PROFILES")
        lbl_profiles.setProperty("class", "StatCardLabel")
        left_layout.addWidget(lbl_profiles)

        self.list_profiles = QListWidget()
        self.list_profiles.setStyleSheet(
            "background-color: #11111B; border: 1px solid #313244; border-radius: 6px; padding: 4px;"
        )
        self.list_profiles.currentTextChanged.connect(self._on_profile_selected)
        left_layout.addWidget(self.list_profiles)

        # Profile Actions Toolbar
        btn_new_prof = QPushButton("+ New Profile...")
        btn_new_prof.setProperty("class", "PrimaryButton")
        btn_new_prof.clicked.connect(self._create_new_profile)
        left_layout.addWidget(btn_new_prof)

        prof_btns_grid = QHBoxLayout()
        prof_btns_grid.setSpacing(8)

        btn_import = QPushButton("Import...")
        btn_import.setProperty("class", "SecondaryButton")
        btn_import.clicked.connect(self._import_profile)
        prof_btns_grid.addWidget(btn_import)

        btn_export = QPushButton("Export...")
        btn_export.setProperty("class", "SecondaryButton")
        btn_export.clicked.connect(self._export_profile)
        prof_btns_grid.addWidget(btn_export)

        left_layout.addLayout(prof_btns_grid)

        self.btn_delete_prof = QPushButton("Delete Selected Profile")
        self.btn_delete_prof.setProperty("class", "DangerButton")
        self.btn_delete_prof.clicked.connect(self._delete_profile)
        left_layout.addWidget(self.btn_delete_prof)

        splitter.addWidget(left_frame)

        # Right Column: Tabbed Editor (Form Editor & JSON Schema Editor)
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(12, 0, 0, 0)
        right_layout.setSpacing(10)

        self.tab_editor = QTabWidget()
        self.tab_editor.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #313244;
                border-radius: 8px;
                background-color: #181825;
            }
            QTabBar::tab {
                background: #1E1E2E;
                color: #A6ADC8;
                padding: 8px 20px;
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

        # Tab 1: Visual Rule Editor Form
        self.form_tab = self._build_form_editor()
        self.tab_editor.addTab(self.form_tab, "Visual Rule Editor (Intuitive)")

        # Tab 2: Advanced JSON Schema Editor
        self.json_tab = self._build_json_editor()
        self.tab_editor.addTab(self.json_tab, "JSON Schema Editor (Advanced)")

        self.tab_editor.currentChanged.connect(self._on_tab_changed)
        right_layout.addWidget(self.tab_editor)

        # Save & Revert Action Bar
        save_bar = QHBoxLayout()
        save_bar.setSpacing(12)

        self.btn_save = QPushButton("Save Profile Changes")
        self.btn_save.setProperty("class", "PrimaryButton")
        self.btn_save.setStyleSheet("background-color: #A6E3A1; color: #11111B; font-weight: bold; padding: 8px 20px;")
        self.btn_save.clicked.connect(self._save_profile)
        save_bar.addWidget(self.btn_save)

        self.btn_revert = QPushButton("Revert Changes")
        self.btn_revert.setProperty("class", "SecondaryButton")
        self.btn_revert.clicked.connect(self._revert_changes)
        save_bar.addWidget(self.btn_revert)

        save_bar.addStretch()
        right_layout.addLayout(save_bar)

        splitter.addWidget(right_widget)
        splitter.setSizes([260, 700])
        main_layout.addWidget(splitter)

        # Load initial profiles
        self._refresh_profiles()

    # -------------------------------------------------------------------------
    # Visual Form Editor
    # -------------------------------------------------------------------------

    def _build_form_editor(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background-color: #181825;")

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        # 1. Profile Metadata
        meta_card = QFrame()
        meta_card.setProperty("class", "CardPanel")
        meta_layout = QVBoxLayout(meta_card)
        meta_layout.setSpacing(8)

        lbl_meta = QLabel("PROFILE INFORMATION")
        lbl_meta.setProperty("class", "StatCardLabel")
        meta_layout.addWidget(lbl_meta)

        row_title = QHBoxLayout()
        row_title.addWidget(QLabel("Title:"))
        self.txt_title = QLineEdit()
        self.txt_title.setPlaceholderText("Profile Display Title")
        row_title.addWidget(self.txt_title)
        meta_layout.addLayout(row_title)

        row_desc = QHBoxLayout()
        row_desc.addWidget(QLabel("Description:"))
        self.txt_desc = QLineEdit()
        self.txt_desc.setPlaceholderText("Brief explanation of profile scope")
        row_desc.addWidget(self.txt_desc)
        meta_layout.addLayout(row_desc)

        row_type = QHBoxLayout()
        row_type.addWidget(QLabel("Device / Schema Type:"))
        self.combo_type = QComboBox()
        self.combo_type.addItems(["solar_inverter", "energy_meter", "iot_telemetry", "generic"])
        row_type.addWidget(self.combo_type)
        row_type.addStretch()
        meta_layout.addLayout(row_type)

        layout.addWidget(meta_card)

        # 2. Top-Level Configuration Rules
        top_card = QFrame()
        top_card.setProperty("class", "CardPanel")
        top_layout = QVBoxLayout(top_card)
        top_layout.setSpacing(8)

        lbl_top = QLabel("TOP-LEVEL DOCUMENT RULES")
        lbl_top.setProperty("class", "StatCardLabel")
        top_layout.addWidget(lbl_top)

        row_req_top = QHBoxLayout()
        row_req_top.addWidget(QLabel("Required Fields (comma-separated):"))
        self.txt_top_req = QLineEdit()
        self.txt_top_req.setPlaceholderText("e.g. parameters, vdinterval, table")
        row_req_top.addWidget(self.txt_top_req)
        top_layout.addLayout(row_req_top)

        row_rec_top = QHBoxLayout()
        row_rec_top.addWidget(QLabel("Recommended Fields:"))
        self.txt_top_rec = QLineEdit()
        self.txt_top_rec.setPlaceholderText("e.g. table, timestamp")
        row_rec_top.addWidget(self.txt_top_rec)
        top_layout.addLayout(row_rec_top)

        layout.addWidget(top_card)

        # 3. Parameter Array Rules
        param_card = QFrame()
        param_card.setProperty("class", "CardPanel")
        param_layout = QVBoxLayout(param_card)
        param_layout.setSpacing(8)

        lbl_param = QLabel("PARAMETER OBJECTS RULES (TELEMETRY REGISTERS)")
        lbl_param.setProperty("class", "StatCardLabel")
        param_layout.addWidget(lbl_param)

        row_param_key = QHBoxLayout()
        row_param_key.addWidget(QLabel("Parameters Array Key Name:"))
        self.txt_param_array_name = QLineEdit("parameters")
        self.txt_param_array_name.setFixedWidth(200)
        row_param_key.addWidget(self.txt_param_array_name)
        row_param_key.addStretch()
        param_layout.addLayout(row_param_key)

        row_param_req = QHBoxLayout()
        row_param_req.addWidget(QLabel("Mandatory Parameter Fields:"))
        self.txt_param_req = QLineEdit()
        self.txt_param_req.setPlaceholderText("e.g. id, tagName, dataType, reg")
        row_param_req.addWidget(self.txt_param_req)
        param_layout.addLayout(row_param_req)

        row_param_rec = QHBoxLayout()
        row_param_rec.addWidget(QLabel("Recommended Parameter Fields:"))
        self.txt_param_rec = QLineEdit()
        self.txt_param_rec.setPlaceholderText("e.g. requestID, mf, Alarm, High, Low, add, vd")
        row_param_rec.addWidget(self.txt_param_rec)
        param_layout.addLayout(row_param_rec)

        row_param_null = QHBoxLayout()
        row_param_null.addWidget(QLabel("Fields That Must NOT Be Null:"))
        self.txt_param_disallow_null = QLineEdit()
        self.txt_param_disallow_null.setPlaceholderText("e.g. id, tagName, dataType, reg")
        row_param_null.addWidget(self.txt_param_disallow_null)
        param_layout.addLayout(row_param_null)

        row_uniq = QHBoxLayout()
        row_uniq.addWidget(QLabel("Unique Identifier Fields (Duplicates Disallowed):"))
        self.txt_unique_fields = QLineEdit()
        self.txt_unique_fields.setPlaceholderText("e.g. tagName, id")
        row_uniq.addWidget(self.txt_unique_fields)
        param_layout.addLayout(row_uniq)

        layout.addWidget(param_card)

        # 4. Field Types Table Editor
        types_card = QFrame()
        types_card.setProperty("class", "CardPanel")
        types_layout = QVBoxLayout(types_card)
        types_layout.setSpacing(8)

        types_header = QHBoxLayout()
        lbl_types = QLabel("FIELD DATA TYPES SPECIFICATION")
        lbl_types.setProperty("class", "StatCardLabel")
        types_header.addWidget(lbl_types)
        types_header.addStretch()

        btn_add_type = QPushButton("+ Add Field Type")
        btn_add_type.setProperty("class", "SecondaryButton")
        btn_add_type.clicked.connect(self._add_type_row)
        types_header.addWidget(btn_add_type)

        btn_del_type = QPushButton("- Remove Selected")
        btn_del_type.setProperty("class", "SecondaryButton")
        btn_del_type.clicked.connect(self._del_type_row)
        types_header.addWidget(btn_del_type)

        types_layout.addLayout(types_header)

        self.table_types = QTableWidget()
        self.table_types.setColumnCount(3)
        self.table_types.setHorizontalHeaderLabels(["Field Name", "Allowed Data Type", "Scope"])
        self.table_types.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_types.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_types.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_types.setMinimumHeight(160)
        types_layout.addWidget(self.table_types)

        layout.addWidget(types_card)

        # 5. Trusted Defaults Table Editor
        defaults_card = QFrame()
        defaults_card.setProperty("class", "CardPanel")
        defaults_layout = QVBoxLayout(defaults_card)
        defaults_layout.setSpacing(8)

        def_header = QHBoxLayout()
        lbl_def = QLabel("TRUSTED DEFAULT VALUES (USED FOR AUTO-RESTORATION)")
        lbl_def.setProperty("class", "StatCardLabel")
        def_header.addWidget(lbl_def)
        def_header.addStretch()

        btn_add_def = QPushButton("+ Add Trusted Default")
        btn_add_def.setProperty("class", "SecondaryButton")
        btn_add_def.clicked.connect(self._add_default_row)
        def_header.addWidget(btn_add_def)

        btn_del_def = QPushButton("- Remove Selected")
        btn_del_def.setProperty("class", "SecondaryButton")
        btn_del_def.clicked.connect(self._del_default_row)
        def_header.addWidget(btn_del_def)

        defaults_layout.addLayout(def_header)

        self.table_defaults = QTableWidget()
        self.table_defaults.setColumnCount(3)
        self.table_defaults.setHorizontalHeaderLabels(["Field Name", "Default Value", "Scope"])
        self.table_defaults.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_defaults.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_defaults.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_defaults.setMinimumHeight(160)
        defaults_layout.addWidget(self.table_defaults)

        layout.addWidget(defaults_card)

        scroll.setWidget(container)
        return scroll

    # -------------------------------------------------------------------------
    # JSON Editor Tab
    # -------------------------------------------------------------------------

    def _build_json_editor(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        json_bar = QHBoxLayout()
        lbl_raw = QLabel("Raw Profile JSON Schema Definition:")
        lbl_raw.setStyleSheet("color: #BAC2DE; font-weight: bold;")
        json_bar.addWidget(lbl_raw)
        json_bar.addStretch()

        btn_format = QPushButton("Format JSON")
        btn_format.setProperty("class", "SecondaryButton")
        btn_format.clicked.connect(self._format_json_editor)
        json_bar.addWidget(btn_format)

        btn_validate_json = QPushButton("Validate Syntax")
        btn_validate_json.setProperty("class", "SecondaryButton")
        btn_validate_json.clicked.connect(self._validate_json_syntax)
        json_bar.addWidget(btn_validate_json)

        layout.addLayout(json_bar)

        self.editor_json = QPlainTextEdit()
        self.editor_json.setStyleSheet(
            "background-color: #11111B; color: #CDD6F4; font-family: Consolas, monospace; "
            "border: 1px solid #313244; border-radius: 6px; font-size: 13px;"
        )
        layout.addWidget(self.editor_json)
        return widget

    # -------------------------------------------------------------------------
    # Profile List & CRUD Handlers
    # -------------------------------------------------------------------------

    def _refresh_profiles(self) -> None:
        profiles = self.profile_mgr.list_profiles()
        self.list_profiles.clear()
        for p in profiles:
            self.list_profiles.addItem(p)

        if profiles:
            if not self.current_profile_name or self.current_profile_name not in profiles:
                self.list_profiles.setCurrentRow(0)
            else:
                items = self.list_profiles.findItems(self.current_profile_name, Qt.MatchFlag.MatchExactly)
                if items:
                    self.list_profiles.setCurrentItem(items[0])

    def _on_profile_selected(self, profile_name: str) -> None:
        if not profile_name:
            return

        self.current_profile_name = profile_name
        try:
            self.current_profile_data = self.profile_mgr.load_profile(profile_name)
        except Exception as err:
            QMessageBox.critical(self, "Load Error", f"Failed to load profile '{profile_name}':\n{err}")
            return

        self._populate_form(self.current_profile_data)
        self.editor_json.setPlainText(json.dumps(self.current_profile_data, indent=2))
        self.btn_delete_prof.setEnabled(profile_name != "solar_inverter_profile.json")

    def _populate_form(self, data: Dict[str, Any]) -> None:
        """Fill the visual form fields from profile dictionary."""
        self.txt_title.setText(data.get("title", ""))
        self.txt_desc.setText(data.get("description", ""))

        ptype = data.get("profile_type", "generic")
        idx = self.combo_type.findText(ptype)
        if idx >= 0:
            self.combo_type.setCurrentIndex(idx)
        else:
            self.combo_type.setCurrentText(ptype)

        struct = data.get("structure", {})
        top = struct.get("top_level", {})
        self.txt_top_req.setText(", ".join(top.get("required", [])))
        self.txt_top_rec.setText(", ".join(top.get("recommended", [])))

        params = struct.get("parameters_array", {})
        self.txt_param_array_name.setText(params.get("field_name", "parameters"))
        self.txt_param_req.setText(", ".join(params.get("required_fields", [])))
        self.txt_param_rec.setText(", ".join(params.get("recommended_fields", [])))
        self.txt_param_disallow_null.setText(", ".join(params.get("disallow_null", [])))

        rules = data.get("rules", {})
        self.txt_unique_fields.setText(", ".join(rules.get("unique_fields", [])))

        # Populate Field Types Table
        top_types = top.get("field_types", {})
        param_types = params.get("field_types", {})
        all_type_entries = []
        for k, v in top_types.items():
            all_type_entries.append((k, v, "Top-Level"))
        for k, v in param_types.items():
            all_type_entries.append((k, v, "Parameter"))

        self.table_types.setRowCount(len(all_type_entries))
        for row, (f_name, f_type, scope) in enumerate(all_type_entries):
            self.table_types.setItem(row, 0, QTableWidgetItem(f_name))

            type_cmb = QComboBox()
            type_cmb.addItems(["integer", "number", "string", "boolean", "array", "object", "string,integer"])
            type_str = ",".join(f_type) if isinstance(f_type, list) else str(f_type)
            type_cmb.setCurrentText(type_str)
            self.table_types.setCellWidget(row, 1, type_cmb)

            scope_cmb = QComboBox()
            scope_cmb.addItems(["Parameter", "Top-Level"])
            scope_cmb.setCurrentText(scope)
            self.table_types.setCellWidget(row, 2, scope_cmb)

        # Populate Defaults Table
        top_defs = top.get("defaults", {})
        param_defs = params.get("defaults", {})
        rule_defs = rules.get("trusted_defaults", {})
        merged_defs = {}
        for k, v in rule_defs.items():
            merged_defs[k] = (v, "Parameter" if k in param_types else "Top-Level")
        for k, v in top_defs.items():
            merged_defs[k] = (v, "Top-Level")
        for k, v in param_defs.items():
            merged_defs[k] = (v, "Parameter")

        self.table_defaults.setRowCount(len(merged_defs))
        for row, (f_name, (f_val, scope)) in enumerate(merged_defs.items()):
            self.table_defaults.setItem(row, 0, QTableWidgetItem(f_name))
            self.table_defaults.setItem(row, 1, QTableWidgetItem(str(f_val)))
            scope_cmb = QComboBox()
            scope_cmb.addItems(["Parameter", "Top-Level"])
            scope_cmb.setCurrentText(scope)
            self.table_defaults.setCellWidget(row, 2, scope_cmb)

    def _collect_form_data(self) -> Dict[str, Any]:
        """Convert visual form inputs into a valid profile dictionary."""
        data = copy.deepcopy(self.current_profile_data) if self.current_profile_data else {}
        data["title"] = self.txt_title.text().strip()
        data["description"] = self.txt_desc.text().strip()
        data["profile_type"] = self.combo_type.currentText().strip()
        data["version"] = data.get("version", "1.1.0")

        if "structure" not in data:
            data["structure"] = {}
        if "rules" not in data:
            data["rules"] = {}

        # Top-level
        top = data["structure"].setdefault("top_level", {})
        top["type"] = "object"
        top["required"] = [f.strip() for f in self.txt_top_req.text().split(",") if f.strip()]
        top["recommended"] = [f.strip() for f in self.txt_top_rec.text().split(",") if f.strip()]
        top["allow_unexpected"] = True
        top_field_types: Dict[str, Any] = {}
        top_defaults: Dict[str, Any] = {}

        # Parameters array
        param_array_name = self.txt_param_array_name.text().strip() or "parameters"
        param_spec = data["structure"].setdefault("parameters_array", {})
        param_spec["field_name"] = param_array_name
        param_spec["required"] = True
        param_spec["required_fields"] = [f.strip() for f in self.txt_param_req.text().split(",") if f.strip()]
        param_spec["recommended_fields"] = [f.strip() for f in self.txt_param_rec.text().split(",") if f.strip()]
        param_spec["disallow_null"] = [f.strip() for f in self.txt_param_disallow_null.text().split(",") if f.strip()]
        param_field_types: Dict[str, Any] = {}
        param_defaults: Dict[str, Any] = {}

        # Collect field types
        for row in range(self.table_types.rowCount()):
            f_item = self.table_types.item(row, 0)
            if not f_item or not f_item.text().strip():
                continue
            f_name = f_item.text().strip()

            t_widget = self.table_types.cellWidget(row, 1)
            t_val = t_widget.currentText() if isinstance(t_widget, QComboBox) else "string"
            if "," in t_val:
                t_val = [x.strip() for x in t_val.split(",")]

            s_widget = self.table_types.cellWidget(row, 2)
            scope = s_widget.currentText() if isinstance(s_widget, QComboBox) else "Parameter"

            if scope == "Top-Level":
                top_field_types[f_name] = t_val
            else:
                param_field_types[f_name] = t_val

        top["field_types"] = top_field_types
        param_spec["field_types"] = param_field_types

        # Collect defaults
        trusted_defaults: Dict[str, Any] = {}
        for row in range(self.table_defaults.rowCount()):
            f_item = self.table_defaults.item(row, 0)
            v_item = self.table_defaults.item(row, 1)
            if not f_item or not f_item.text().strip():
                continue
            f_name = f_item.text().strip()
            v_raw = v_item.text().strip() if v_item else ""

            # Attempt numeric conversion
            val_parsed: Any = v_raw
            if v_raw.isdigit():
                val_parsed = int(v_raw)
            else:
                try:
                    val_parsed = float(v_raw)
                except ValueError:
                    if v_raw.lower() in ("true", "false"):
                        val_parsed = (v_raw.lower() == "true")

            s_widget = self.table_defaults.cellWidget(row, 2)
            scope = s_widget.currentText() if isinstance(s_widget, QComboBox) else "Parameter"

            trusted_defaults[f_name] = val_parsed
            if scope == "Top-Level":
                top_defaults[f_name] = val_parsed
            else:
                param_defaults[f_name] = val_parsed

        top["defaults"] = top_defaults
        param_spec["defaults"] = param_defaults

        # Rules
        rules = data["rules"]
        rules["unique_fields"] = [f.strip() for f in self.txt_unique_fields.text().split(",") if f.strip()]
        rules["tag_name_field"] = "tagName" if "tagName" in rules["unique_fields"] else (rules["unique_fields"][0] if rules["unique_fields"] else "id")
        rules["trusted_defaults"] = trusted_defaults
        rules["allow_null_fields"] = False

        return data

    def _add_type_row(self) -> None:
        row = self.table_types.rowCount()
        self.table_types.insertRow(row)
        self.table_types.setItem(row, 0, QTableWidgetItem("newField"))
        cmb_type = QComboBox()
        cmb_type.addItems(["integer", "number", "string", "boolean", "array", "object"])
        self.table_types.setCellWidget(row, 1, cmb_type)
        cmb_scope = QComboBox()
        cmb_scope.addItems(["Parameter", "Top-Level"])
        self.table_types.setCellWidget(row, 2, cmb_scope)

    def _del_type_row(self) -> None:
        row = self.table_types.currentRow()
        if row >= 0:
            self.table_types.removeRow(row)

    def _add_default_row(self) -> None:
        row = self.table_defaults.rowCount()
        self.table_defaults.insertRow(row)
        self.table_defaults.setItem(row, 0, QTableWidgetItem("newField"))
        self.table_defaults.setItem(row, 1, QTableWidgetItem("0"))
        cmb_scope = QComboBox()
        cmb_scope.addItems(["Parameter", "Top-Level"])
        self.table_defaults.setCellWidget(row, 2, cmb_scope)

    def _del_default_row(self) -> None:
        row = self.table_defaults.currentRow()
        if row >= 0:
            self.table_defaults.removeRow(row)

    def _on_tab_changed(self, index: int) -> None:
        if index == 1:
            # Switching to JSON view: update JSON editor from form
            form_data = self._collect_form_data()
            self.editor_json.setPlainText(json.dumps(form_data, indent=2))
        elif index == 0:
            # Switching to Form view: update form from JSON editor if valid
            try:
                data = json.loads(self.editor_json.toPlainText())
                self._populate_form(data)
                self.current_profile_data = data
            except Exception:
                pass

    def _format_json_editor(self) -> None:
        try:
            data = json.loads(self.editor_json.toPlainText())
            self.editor_json.setPlainText(json.dumps(data, indent=2))
        except Exception as err:
            QMessageBox.warning(self, "Syntax Error", f"Cannot format invalid JSON:\n{err}")

    def _validate_json_syntax(self) -> None:
        try:
            json.loads(self.editor_json.toPlainText())
            QMessageBox.information(self, "Valid Schema", "Profile JSON syntax is completely valid!")
        except Exception as err:
            QMessageBox.critical(self, "Invalid Syntax", f"Syntax error found:\n{err}")

    # -------------------------------------------------------------------------
    # CRUD Operations
    # -------------------------------------------------------------------------

    def _create_new_profile(self) -> None:
        name, ok = QInputDialog.getText(
            self,
            "Create Validation Profile",
            "Enter filename for new profile (e.g. meter_profile.json):",
        )
        if not ok or not name.strip():
            return

        filename = name.strip()
        if not filename.endswith(".json"):
            filename += ".json"

        target_file = PROFILES_DIR / filename
        if target_file.exists():
            QMessageBox.warning(self, "Already Exists", f"Profile '{filename}' already exists.")
            return

        template_data = {
            "title": f"Custom {Path(filename).stem.replace('_', ' ').title()}",
            "description": "Custom validation profile configuration",
            "profile_type": "custom",
            "version": "1.0.0",
            "structure": {
                "top_level": {
                    "type": "object",
                    "required": ["parameters"],
                    "field_types": {"parameters": "array"},
                    "allow_unexpected": True,
                },
                "parameters_array": {
                    "field_name": "parameters",
                    "required": True,
                    "required_fields": ["id", "tagName"],
                    "field_types": {"id": "integer", "tagName": "string"},
                    "disallow_null": ["id", "tagName"],
                },
            },
            "rules": {
                "unique_fields": ["tagName", "id"],
                "tag_name_field": "tagName",
                "trusted_defaults": {},
            },
        }

        try:
            self.profile_mgr.save_profile(filename, template_data)
            self._refresh_profiles()
            items = self.list_profiles.findItems(filename, Qt.MatchFlag.MatchExactly)
            if items:
                self.list_profiles.setCurrentItem(items[0])
            QMessageBox.information(self, "Created", f"Profile '{filename}' created successfully.")
        except Exception as err:
            QMessageBox.critical(self, "Creation Error", f"Failed to create profile:\n{err}")

    def _delete_profile(self) -> None:
        if not self.current_profile_name:
            return

        if self.current_profile_name == "solar_inverter_profile.json":
            QMessageBox.warning(self, "Protected Profile", "The default solar inverter profile cannot be deleted.")
            return

        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to permanently delete profile '{self.current_profile_name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        file_path = PROFILES_DIR / self.current_profile_name
        try:
            if file_path.exists():
                file_path.unlink()
            if self.current_profile_name in self.profile_mgr._profiles_cache:
                del self.profile_mgr._profiles_cache[self.current_profile_name]
            QMessageBox.information(self, "Deleted", f"Profile '{self.current_profile_name}' deleted.")
            self._refresh_profiles()
        except Exception as err:
            QMessageBox.critical(self, "Delete Error", f"Could not delete profile:\n{err}")

    def _import_profile(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Validation Profile",
            "",
            "JSON Profiles (*.json);;All Files (*.*)",
        )
        if not file_path:
            return

        p = Path(file_path)
        dest = PROFILES_DIR / p.name
        try:
            shutil.copy2(p, dest)
            self._refresh_profiles()
            items = self.list_profiles.findItems(p.name, Qt.MatchFlag.MatchExactly)
            if items:
                self.list_profiles.setCurrentItem(items[0])
            QMessageBox.information(self, "Import Successful", f"Profile '{p.name}' imported successfully.")
        except Exception as err:
            QMessageBox.critical(self, "Import Failed", f"Could not import profile:\n{err}")

    def _export_profile(self) -> None:
        if not self.current_profile_name:
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Validation Profile",
            self.current_profile_name,
            "JSON Profiles (*.json);;All Files (*.*)",
        )
        if not save_path:
            return

        source = PROFILES_DIR / self.current_profile_name
        try:
            shutil.copy2(source, save_path)
            QMessageBox.information(self, "Export Successful", f"Profile exported to:\n{save_path}")
        except Exception as err:
            QMessageBox.critical(self, "Export Failed", f"Could not export profile:\n{err}")

    def _save_profile(self) -> None:
        if not self.current_profile_name:
            return

        # Determine which view is active
        if self.tab_editor.currentIndex() == 0:
            data = self._collect_form_data()
        else:
            try:
                data = json.loads(self.editor_json.toPlainText())
            except Exception as err:
                QMessageBox.critical(self, "Syntax Error", f"Cannot save invalid JSON in schema view:\n{err}")
                return

        try:
            self.profile_mgr.save_profile(self.current_profile_name, data)
            self.current_profile_data = data
            self.editor_json.setPlainText(json.dumps(data, indent=2))
            self._populate_form(data)
            QMessageBox.information(
                self,
                "Profile Saved",
                f"Validation profile '{self.current_profile_name}' saved successfully!"
            )
        except Exception as err:
            QMessageBox.critical(self, "Save Error", f"Failed to save profile:\n{err}")

    def _revert_changes(self) -> None:
        if self.current_profile_name:
            self._on_profile_selected(self.current_profile_name)
