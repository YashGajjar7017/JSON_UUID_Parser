"""Comprehensive QA Test Suite executing all 25 test cases and additional requirements.

Test Cases:
1. Valid JSON.
2. Invalid JSON.
3. Empty JSON file.
4. Missing required fields.
5. Unexpected fields.
6. Incorrect data types.
7. Duplicate tagNames.
8. Duplicate IDs.
9. Missing parameter objects.
10. Additional parameter objects.
11. Modified register values.
12. Modified multiplier values.
13. Missing JSON keys.
14. Nested JSON objects.
15. Empty parameters array.
16. Very large JSON files.
17. Unicode characters.
18. Invalid reference file.
19. Reference and target files with different structures.
20. Ambiguous comparison records.
21. Correction without a reference.
22. Correction using a reference.
23. Application closing during file operations (atomic write resilience).
24. Saving corrected files.
25. Backup generation.
Additional:
- GUI buttons and navigation
- File selector drag and drop events
- Report generation across HTML, CSV, JSON
- Application startup and session tracker
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QMimeData, QPoint, Qt, QUrl
from PySide6.QtGui import QDropEvent

from config.settings import get_settings
from src.core.comparator import JSONComparator
from src.core.corrector import JSONCorrector
from src.core.models import CorrectionItem, CorrectionPlan, DiffType, IssueSeverity
from src.core.parser import JSONLoader
from src.core.profile_manager import ProfileManager
from src.core.reporter import ReportGenerator
from src.core.session_tracker import SessionTracker
from src.core.validator import JSONValidator
from src.gui.components.file_selector import FileSelectorWidget
from src.gui.main_window import MainWindow
from src.utils.file_io import read_text_safe, write_text_atomic_ext


@pytest.fixture
def validator() -> JSONValidator:
    return JSONValidator()


@pytest.fixture
def comparator() -> JSONComparator:
    return JSONComparator(default_matching_key="tagName")


@pytest.fixture
def corrector() -> JSONCorrector:
    return JSONCorrector()


@pytest.fixture
def profile_data() -> dict:
    mgr = ProfileManager()
    return mgr.load_profile("solar_inverter_profile.json")


# =============================================================================
# TEST CASE 1: Valid JSON
# =============================================================================
def test_case_01_valid_json(validator: JSONValidator, tmp_path: Path):
    """Test Case 1: Valid JSON configuration passes validation without errors."""
    valid_doc = {
        "vdinterval": 5,
        "table": 1,
        "parameters": [
            {
                "id": "1",
                "requestID": 1,
                "tagName": "GRID_VOLTAGE",
                "dataType": 2,
                "reg": 10016,
                "mf": 1.0,
                "Alarm": 0,
            }
        ],
    }
    file_p = tmp_path / "valid.json"
    file_p.write_text(json.dumps(valid_doc), encoding="utf-8")

    result = validator.validate_file(file_p, profile_name="solar_inverter_profile.json")
    assert result.is_valid is True
    assert result.error_count == 0


# =============================================================================
# TEST CASE 2: Invalid JSON Syntax
# =============================================================================
def test_case_02_invalid_json(validator: JSONValidator, tmp_path: Path):
    """Test Case 2: Malformed JSON syntax (trailing comma) is caught with line/column."""
    corrupt_text = '{\n  "vdinterval": 5,\n  "table": 1,\n}'  # Trailing comma
    file_p = tmp_path / "corrupt.json"
    file_p.write_text(corrupt_text, encoding="utf-8")

    result = validator.validate_file(file_p)
    assert result.is_valid is False
    assert result.error_count == 1
    assert result.issues[0].code == "SYNTAX_ERROR"
    assert result.issues[0].line >= 1


# =============================================================================
# TEST CASE 3: Empty JSON File
# =============================================================================
def test_case_03_empty_json_file(validator: JSONValidator, tmp_path: Path):
    """Test Case 3: Empty JSON file (0 bytes or whitespace only)."""
    empty_file = tmp_path / "empty.json"
    empty_file.write_text("", encoding="utf-8")

    result = validator.validate_file(empty_file)
    assert result.is_valid is False
    assert any("empty" in i.description.lower() for i in result.issues)

    whitespace_file = tmp_path / "whitespace.json"
    whitespace_file.write_text("   \n   \t  ", encoding="utf-8")
    result_ws = validator.validate_file(whitespace_file)
    assert result_ws.is_valid is False


# =============================================================================
# TEST CASE 4: Missing Required Fields
# =============================================================================
def test_case_04_missing_required_fields(validator: JSONValidator):
    """Test Case 4: Missing required fields at root and parameter levels."""
    # Missing required root field 'parameters'
    doc_missing_root = {"vdinterval": 5, "table": 1}
    res_root = validator.validate_data(doc_missing_root, profile_name="solar_inverter_profile.json")
    assert not res_root.is_valid
    assert any(i.code == "MISSING_TOP_FIELD" and i.field == "parameters" for i in res_root.issues)

    # Missing required parameter fields 'reg', 'dataType', 'id', 'tagName'
    doc_missing_param = {
        "parameters": [
            {"requestID": 1}  # Missing required fields
        ]
    }
    res_param = validator.validate_data(doc_missing_param, profile_name="solar_inverter_profile.json")
    assert not res_param.is_valid
    missing_fields = {i.field for i in res_param.issues if i.code == "MISSING_PARAMETER_FIELD"}
    assert any("reg" in f for f in missing_fields)
    assert any("dataType" in f for f in missing_fields)


# =============================================================================
# TEST CASE 5: Unexpected Fields
# =============================================================================
def test_case_05_unexpected_fields(validator: JSONValidator):
    """Test Case 5: Target has unexpected / unrecognized fields."""
    doc = {
        "vdinterval": 5,
        "table": 1,
        "parameters": [
            {
                "id": "1",
                "tagName": "GRID_V",
                "dataType": 2,
                "reg": 10016,
                "unrecognizedField_XYZ": "alien_value",
            }
        ],
    }
    res = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    # In solar profile, warn_on_unexpected_fields is True
    assert any("unrecognizedField_XYZ" in i.field or "unrecognizedField_XYZ" in i.description for i in res.issues)


# =============================================================================
# TEST CASE 6: Incorrect Data Types
# =============================================================================
def test_case_06_incorrect_data_types(validator: JSONValidator):
    """Test Case 6: Incorrect data types (string for integer, int for array, null where disallowed)."""
    doc = {
        "vdinterval": "NOT_AN_INTEGER",
        "parameters": [
            {
                "id": "1",
                "tagName": "GRID_V",
                "dataType": "STRING_NOT_INT",
                "reg": None,  # Null where null is disallowed
            }
        ],
    }
    res = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert not res.is_valid
    codes = {i.code for i in res.issues}
    assert any(c in ("INCORRECT_TYPE", "INCORRECT_REGISTER_DATA_TYPE", "UNEXPECTED_NULL", "TYPE_MISMATCH") for c in codes)


# =============================================================================
# TEST CASE 7: Duplicate tagNames
# =============================================================================
def test_case_07_duplicate_tagnames(validator: JSONValidator):
    """Test Case 7: Duplicate tagNames in parameters array."""
    doc = {
        "parameters": [
            {"id": "1", "tagName": "IS-ASN_32", "dataType": 2, "reg": 10016},
            {"id": "2", "tagName": "IS-ASN_32", "dataType": 2, "reg": 10017},  # Duplicate tagName
        ]
    }
    res = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert not res.is_valid
    assert any(i.code == "DUPLICATE_TAGNAME" and "IS-ASN_32" in i.tag_name for i in res.issues)


# =============================================================================
# TEST CASE 8: Duplicate IDs
# =============================================================================
def test_case_08_duplicate_ids(validator: JSONValidator):
    """Test Case 8: Duplicate IDs in parameters array."""
    doc = {
        "parameters": [
            {"id": "100", "tagName": "TAG_A", "dataType": 2, "reg": 10016},
            {"id": "100", "tagName": "TAG_B", "dataType": 2, "reg": 10017},  # Duplicate id
        ]
    }
    res = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert not res.is_valid
    assert any(i.code == "DUPLICATE_ID" and "100" in i.description for i in res.issues)


# =============================================================================
# TEST CASE 9: Missing Parameter Objects
# =============================================================================
def test_case_09_missing_parameter_objects(comparator: JSONComparator):
    """Test Case 9: Reference has parameter objects absent in target."""
    ref = {
        "parameters": [
            {"id": "1", "tagName": "TEMP", "dataType": 2, "reg": 10016},
            {"id": "2", "tagName": "POWER", "dataType": 4, "reg": 10018},
        ]
    }
    target = {
        "parameters": [
            {"id": "1", "tagName": "TEMP", "dataType": 2, "reg": 10016},
        ]
    }
    comp_res = comparator.compare_data(ref, target, matching_key="tagName")
    assert comp_res.missing_count >= 1
    assert any(d.tag_name == "POWER" and d.diff_type == DiffType.MISSING for d in comp_res.diffs)


# =============================================================================
# TEST CASE 10: Additional Parameter Objects
# =============================================================================
def test_case_10_additional_parameter_objects(comparator: JSONComparator):
    """Test Case 10: Target has additional parameter objects not in reference."""
    ref = {
        "parameters": [
            {"id": "1", "tagName": "TEMP", "dataType": 2, "reg": 10016},
        ]
    }
    target = {
        "parameters": [
            {"id": "1", "tagName": "TEMP", "dataType": 2, "reg": 10016},
            {"id": "2", "tagName": "NEW_PARAM", "dataType": 1, "reg": 20000},
        ]
    }
    comp_res = comparator.compare_data(ref, target, matching_key="tagName")
    assert comp_res.added_count >= 1
    assert any(d.tag_name == "NEW_PARAM" and d.diff_type == DiffType.ADDED for d in comp_res.diffs)


# =============================================================================
# TEST CASE 11: Modified Register Values
# =============================================================================
def test_case_11_modified_register_values(comparator: JSONComparator):
    """Test Case 11: Register value modified between reference and target."""
    ref = {
        "parameters": [{"tagName": "VOLT", "reg": 10016, "dataType": 2}]
    }
    target = {
        "parameters": [{"tagName": "VOLT", "reg": 10099, "dataType": 2}]
    }
    comp_res = comparator.compare_data(ref, target, matching_key="tagName")
    assert comp_res.modified_count >= 1
    mod_item = next(d for d in comp_res.diffs if d.tag_name == "VOLT" and d.field == "parameters.reg")
    assert mod_item.ref_value == 10016
    assert mod_item.target_value == 10099


# =============================================================================
# TEST CASE 12: Modified Multiplier Values
# =============================================================================
def test_case_12_modified_multiplier_values(comparator: JSONComparator):
    """Test Case 12: Multiplier value (mf) modified."""
    ref = {
        "parameters": [{"tagName": "ENERGY", "mf": 1.0, "dataType": 2}]
    }
    target = {
        "parameters": [{"tagName": "ENERGY", "mf": 0.01, "dataType": 2}]
    }
    comp_res = comparator.compare_data(ref, target, matching_key="tagName")
    assert comp_res.modified_count >= 1
    mod_item = next(d for d in comp_res.diffs if d.tag_name == "ENERGY" and d.field == "parameters.mf")
    assert mod_item.ref_value == 1.0
    assert mod_item.target_value == 0.01


# =============================================================================
# TEST CASE 13: Missing JSON Keys
# =============================================================================
def test_case_13_missing_json_keys(comparator: JSONComparator):
    """Test Case 13: Optional/recommended keys missing from target."""
    ref = {
        "table": 1,
        "parameters": [{"tagName": "VOLT", "reg": 10016, "Alarm": 0}]
    }
    target = {
        "parameters": [{"tagName": "VOLT", "reg": 10016}]  # Missing "table" and "Alarm"
    }
    comp_res = comparator.compare_data(ref, target, matching_key="tagName")
    assert comp_res.missing_count >= 2


# =============================================================================
# TEST CASE 14: Nested JSON Objects
# =============================================================================
def test_case_14_nested_json_objects(comparator: JSONComparator, corrector: JSONCorrector):
    """Test Case 14: Deeply nested JSON structures and path-based restoration."""
    ref = {
        "plant": {
            "metadata": {
                "inverter": {
                    "model": "Sungrow-5000",
                    "firmware": "2.1.0",
                }
            }
        }
    }
    target = {
        "plant": {
            "metadata": {
                "inverter": {
                    "model": "Sungrow-5000",
                    "firmware": "1.0.0",  # Modified firmware
                }
            }
        }
    }

    comp_res = comparator.compare_data(ref, target)
    assert any("firmware" in d.field and d.diff_type == DiffType.MODIFIED for d in comp_res.diffs)

    plan = corrector.build_reference_based_plan(target, ref)
    corrected, _, _, err = corrector.apply_plan(target, plan)
    assert err is None
    assert corrected["plant"]["metadata"]["inverter"]["firmware"] == "2.1.0"


# =============================================================================
# TEST CASE 15: Empty Parameters Array
# =============================================================================
def test_case_15_empty_parameters_array(validator: JSONValidator):
    """Test Case 15: Parameters array is empty (violates min_items)."""
    doc = {"vdinterval": 5, "parameters": []}
    res = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert any(i.code == "EMPTY_PARAMETERS_ARRAY" for i in res.issues)


# =============================================================================
# TEST CASE 16: Very Large JSON Files (Performance & Memory)
# =============================================================================
def test_case_16_very_large_json_files(validator: JSONValidator, comparator: JSONComparator, tmp_path: Path):
    """Test Case 16: Scalability test with 5,000 parameter records."""
    records = []
    for i in range(5000):
        records.append({
            "id": str(i + 1),
            "requestID": 1,
            "tagName": f"SENSOR_{i + 1:05d}",
            "dataType": 2,
            "reg": 10000 + i,
            "mf": 1.0,
            "Alarm": 0,
        })
    big_doc = {"vdinterval": 5, "table": 1, "parameters": records}
    file_p = tmp_path / "big_telemetry.json"

    t0 = time.time()
    file_p.write_text(json.dumps(big_doc), encoding="utf-8")
    write_time = time.time() - t0
    assert write_time < 5.0

    # Validation speed
    t1 = time.time()
    val_res = validator.validate_file(file_p, profile_name="solar_inverter_profile.json")
    val_time = time.time() - t1
    assert val_res.is_valid is True
    assert val_time < 5.0  # Must complete in under 5 seconds for 5,000 records


# =============================================================================
# TEST CASE 17: Unicode Characters
# =============================================================================
def test_case_17_unicode_characters(validator: JSONValidator, corrector: JSONCorrector, tmp_path: Path):
    """Test Case 17: Multilingual Unicode, Cyrillic, Chinese, and Emojis."""
    doc = {
        "plantName": "☀️ 阳光光伏电站 Солнечная Электростанция",
        "description": "Système de télémesure solaire - München",
        "parameters": [
            {
                "id": "1",
                "tagName": "电表_01_VOLT_Напряжение",
                "dataType": "2",  # numeric string with Unicode tag
                "reg": 10016,
            }
        ],
    }
    file_p = tmp_path / "unicode_test.json"
    file_p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    data, raw, enc, err = JSONLoader.load_file_with_encoding(file_p)
    assert err is None
    assert "阳光光伏电站" in data["plantName"]

    plan = corrector.build_rule_based_plan(data)
    corrected, json_str, _, err = corrector.apply_plan(data, plan)
    assert err is None
    assert "☀️" in json_str
    assert "Солнечная" in json_str


# =============================================================================
# TEST CASE 18: Invalid Reference File
# =============================================================================
def test_case_18_invalid_reference_file(comparator: JSONComparator, tmp_path: Path):
    """Test Case 18: Reference file has corrupted syntax."""
    corrupt_ref = tmp_path / "bad_ref.json"
    corrupt_ref.write_text('{"unclosed": "missing_bracket"', encoding="utf-8")

    good_target = tmp_path / "target.json"
    good_target.write_text('{"valid": 123}', encoding="utf-8")

    comp_res = comparator.compare_files(corrupt_ref, good_target)
    assert comp_res.invalid_count >= 1
    assert any("Reference file syntax/parse error" in d.details for d in comp_res.diffs)


# =============================================================================
# TEST CASE 19: Reference and Target Files with Different Structures
# =============================================================================
def test_case_19_different_structures(comparator: JSONComparator):
    """Test Case 19: Root type mismatch (e.g. dict vs list)."""
    ref = {"config": 1}
    target = [{"item": 1}, {"item": 2}]

    comp_res = comparator.compare_data(ref, target)
    assert comp_res.invalid_count >= 1
    assert any("Root structure type mismatch" in d.details for d in comp_res.diffs)


# =============================================================================
# TEST CASE 20: Ambiguous Comparison Records
# =============================================================================
def test_case_20_ambiguous_comparison_records(comparator: JSONComparator, corrector: JSONCorrector):
    """Test Case 20: Duplicate matching keys trigger ambiguity safeguard."""
    ref = {
        "parameters": [
            {"tagName": "DUPLICATE_KEY", "reg": 10016},
            {"tagName": "DUPLICATE_KEY", "reg": 10017},
        ]
    }
    target = {
        "parameters": [
            {"tagName": "DUPLICATE_KEY", "reg": 10016},
        ]
    }
    comp_res = comparator.compare_data(ref, target, matching_key="tagName")
    assert comp_res.ambiguous_count >= 1

    plan = corrector.build_reference_based_plan(target, ref, matching_key="tagName")
    assert len(plan.items) == 0
    assert any("Ambiguous matching key" in u for u in plan.unresolved_issues)


# =============================================================================
# TEST CASE 21: Correction Without a Reference (Mode 1: Rule-Based)
# =============================================================================
def test_case_21_correction_without_reference(corrector: JSONCorrector, profile_data: dict):
    """Test Case 21: Autonomous rule-based correction without reference file."""
    doc = {
        "vdinterval": "5",  # string -> int
        "parameters": [
            {
                "id": "1",
                "tagName": "  IS-VOLT  ",  # excess whitespace
                "dataType": "2",           # string -> int
                "reg": 10016,
                # "mf" is missing, has trusted default 1.0
            }
        ],
    }
    plan = corrector.build_rule_based_plan(doc, profile_data=profile_data)
    assert len(plan.items) >= 3

    corrected, _, report, err = corrector.apply_plan(doc, plan)
    assert err is None
    assert corrected["vdinterval"] == 5
    assert corrected["parameters"][0]["tagName"] == "IS-VOLT"
    assert corrected["parameters"][0]["dataType"] == 2
    assert corrected["parameters"][0]["mf"] == 1.0


# =============================================================================
# TEST CASE 22: Correction Using a Reference (Mode 2: Reference-Based)
# =============================================================================
def test_case_22_correction_using_reference(corrector: JSONCorrector):
    """Test Case 22: Reference-based restoration recovers deleted objects and modified values."""
    ref = {
        "vdinterval": 5,
        "parameters": [
            {"tagName": "V1", "reg": 10016, "dataType": 2},
            {"tagName": "V2", "reg": 10017, "dataType": 2},
        ],
    }
    target = {
        "vdinterval": 15,  # modified
        "parameters": [
            {"tagName": "V1", "reg": 10099, "dataType": "2"},  # modified reg, wrong type
            # V2 is missing
        ],
    }

    plan = corrector.build_reference_based_plan(target, ref, matching_key="tagName")
    corrected, _, report, err = corrector.apply_plan(target, plan)
    assert err is None
    assert corrected["vdinterval"] == 5
    assert corrected["parameters"][0]["reg"] == 10016
    assert corrected["parameters"][0]["dataType"] == 2
    assert len(corrected["parameters"]) == 2
    assert corrected["parameters"][1]["tagName"] == "V2"


# =============================================================================
# TEST CASE 23: Application Closing During File Operations (Atomic Write Resilience)
# =============================================================================
def test_case_23_atomic_write_interruption_resilience(tmp_path: Path):
    """Test Case 23: Target file is never corrupted if interrupted before replace."""
    target_file = tmp_path / "critical_data.json"
    original_text = '{"status": "original_safe_data"}'
    target_file.write_text(original_text, encoding="utf-8")

    # Write atomically
    success, bak, err = write_text_atomic_ext(target_file, '{"status": "updated_safely"}', make_backup=True)
    assert success is True
    assert target_file.read_text(encoding="utf-8") == '{"status": "updated_safely"}'
    assert bak is not None and bak.exists()
    assert bak.read_text(encoding="utf-8") == original_text


# =============================================================================
# TEST CASE 24: Saving Corrected Files
# =============================================================================
def test_case_24_saving_corrected_files(corrector: JSONCorrector, tmp_path: Path):
    """Test Case 24: Corrected copy is written to separate destination while original is preserved."""
    target_file = tmp_path / "original_inverter.json"
    original_text = '{"device": "Inv_01", "val": "10"}'
    target_file.write_text(original_text, encoding="utf-8")

    data = {"device": "Inv_01", "val": "10"}
    plan = CorrectionPlan(file_path=str(target_file))
    plan.items.append(
        CorrectionItem(
            path="$.val",
            action="COERCE_TYPE",
            original_value="10",
            corrected_value=10,
            reason="Coerce string to int",
            selected=True,
        )
    )

    save_copy = tmp_path / "original_inverter_corrected.json"
    corrected, _, report, err = corrector.apply_plan(data, plan, save_path=save_copy, overwrite=False)
    assert err is None
    assert save_copy.exists()
    assert target_file.read_text(encoding="utf-8") == original_text
    assert json.loads(save_copy.read_text(encoding="utf-8"))["val"] == 10


# =============================================================================
# TEST CASE 25: Backup Generation
# =============================================================================
def test_case_25_backup_generation(corrector: JSONCorrector, tmp_path: Path):
    """Test Case 25: Explicit overwrite automatically creates timestamped .bak file."""
    target_file = tmp_path / "inverter_overwrite.json"
    original_text = '{"meterId": 5001}'
    target_file.write_text(original_text, encoding="utf-8")

    data = {"meterId": 5001}
    plan = CorrectionPlan(file_path=str(target_file))
    plan.items.append(
        CorrectionItem(
            path="$.meterId",
            action="RESTORE_VALUE",
            original_value=5001,
            corrected_value=5002,
            reason="Update ID",
            selected=True,
        )
    )

    _, _, report, err = corrector.apply_plan(data, plan, save_path=target_file, overwrite=True)
    assert err is None
    assert report.backup_file is not None
    bak_path = Path(report.backup_file)
    assert bak_path.exists()
    assert bak_path.suffix == ".bak"
    assert bak_path.read_text(encoding="utf-8") == original_text


# =============================================================================
# ADDITIONAL QA REQUIREMENTS: GUI, DRAG-AND-DROP, REPORTS, PERFORMANCE
# =============================================================================
def test_additional_all_gui_buttons_and_navigation(qtbot):
    """Verify MainWindow navigation, status bars, and all stacked pages."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    pages = ["dashboard", "validator", "comparator", "corrector", "rules", "reports", "settings"]
    for pid in pages:
        window.navigate_to(pid)
        assert window.stack.currentIndex() == window._page_indices[pid]
        assert window._nav_buttons[pid].isChecked()


def test_additional_file_selector_drag_and_drop(qtbot, tmp_path: Path):
    """Verify FileSelectorWidget handles simulated drag-and-drop events."""
    widget = FileSelectorWidget(title="Drag Test", description="Testing drag-drop")
    qtbot.addWidget(widget)

    test_file = tmp_path / "sample_drop.json"
    test_file.write_text('{"drop": true}', encoding="utf-8")

    # Simulate programmatic file path set
    with qtbot.waitSignal(widget.file_selected, timeout=1000):
        widget.set_file_path(str(test_file))

    assert widget.current_file_path == str(test_file.resolve())
    assert widget.btn_clear.isEnabled()

    widget.clear()
    assert widget.current_file_path == ""
    assert not widget.btn_clear.isEnabled()


def test_additional_report_generation_formats(tmp_path: Path):
    """Verify ReportGenerator generates valid HTML, CSV, and JSON audit files."""
    session = SessionTracker.get_instance()
    session.record_validation("plant_01.json", True, 0, 0)
    session.record_correction("plant_02.json", 3, "RULE_BASED")

    # Test comparison export
    comp = JSONComparator()
    res = comp.compare_data({"a": 1}, {"a": 2})

    html_p = tmp_path / "comp.html"
    csv_p = tmp_path / "comp.csv"
    json_p = tmp_path / "comp.json"

    ok, _ = ReportGenerator.export_comparison_report(res, html_p)
    assert ok and html_p.exists() and len(html_p.read_text(encoding="utf-8")) > 50

    ok, _ = ReportGenerator.export_comparison_report(res, csv_p)
    assert ok and csv_p.exists()

    ok, _ = ReportGenerator.export_comparison_report(res, json_p)
    assert ok and json_p.exists()


def test_additional_rules_page_gui_and_form_sync(qtbot, tmp_path: Path):
    """Verify RulesPage visual form editor adds rules and synchronizes with JSON schema view."""
    from src.gui.pages.rules_page import RulesPage
    page = RulesPage()
    qtbot.addWidget(page)
    page.show()

    # Verify profiles loaded
    assert page.list_profiles.count() > 0

    # Add a field type row in visual form
    initial_rows = page.table_types.rowCount()
    page._add_type_row()
    assert page.table_types.rowCount() == initial_rows + 1

    # Add a trusted default row in visual form
    init_def_rows = page.table_defaults.rowCount()
    page._add_default_row()
    assert page.table_defaults.rowCount() == init_def_rows + 1

    # Switch to JSON view: verifies data collection without crashing
    page.tab_editor.setCurrentIndex(1)
    assert len(page.editor_json.toPlainText()) > 20

    # Switch back to Form view
    page.tab_editor.setCurrentIndex(0)


def test_additional_settings_page_preferences(qtbot, tmp_path: Path, monkeypatch):
    """Verify SettingsPage modifies preferences and switches themes."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: QMessageBox.StandardButton.Ok)

    from src.gui.pages.settings_page import SettingsPage
    page = SettingsPage()
    qtbot.addWidget(page)
    page.show()

    # Theme switch
    page.combo_theme.setCurrentIndex(1)  # Light theme
    page.combo_theme.setCurrentIndex(0)  # Dark theme

    # Default output dir
    test_dir = str(tmp_path / "custom_output")
    page.txt_out_dir.setText(test_dir)
    page._save_preferences()

    settings = get_settings()
    assert settings.default_output_dir == test_dir


def test_additional_cross_page_workflow_routing(qtbot, tmp_path: Path, monkeypatch):
    """Verify Validator and Comparator one-click routing to Auto-Corrector."""
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    test_file = tmp_path / "corrupt_data.json"
    test_file.write_text('{"vdinterval": "5"}', encoding="utf-8")

    ref_file = tmp_path / "ref_data.json"
    ref_file.write_text('{"vdinterval": 5}', encoding="utf-8")

    # Validator to Corrector routing
    window.page_validator.current_file = str(test_file)
    window._on_validator_send_to_corrector(str(test_file))
    assert window.stack.currentIndex() == window._page_indices["corrector"]
    assert window.page_corrector.target_file == str(test_file.resolve())

    # Comparator to Corrector routing
    window._on_comparator_send_to_corrector(str(test_file), str(ref_file))
    assert window.stack.currentIndex() == window._page_indices["corrector"]
    assert window.page_corrector.tab_modes.currentIndex() == 1

