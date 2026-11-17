"""Comprehensive test suite for JSON Auto-Correction Engine.

Tests every scenario:
- Mode 1: Rule-Based Correction
  - Numeric string coercion to integer
  - Float string coercion to integer
  - Ambiguous / uncoercible value protection (no guessing)
  - String whitespace trimming
  - Normalizing JSON formatting
  - Restoring missing fields with trusted defaults
  - Unresolved issues when missing field has no trusted default
  - Safety with malformed/unparseable JSON syntax
- Mode 2: Reference-Based Correction
  - Restoring missing fields
  - Restoring modified values
  - Recovering deleted parameter objects
  - Removing unwanted fields when explicitly selected
  - Correcting data types using reference values
  - Preserving all unrelated values
  - Duplicate matching key ambiguity protection
- Safety & File I/O
  - Non-destructive save to copy
  - Atomic overwrite with timestamped backup (.bak)
  - Encoding preservation (UTF-8, UTF-8-sig, Latin-1)
  - Individual selection / rejection of proposed corrections
- Reports & Auditing
  - HTML, CSV, and JSON report generation
- GUI
  - CorrectorPage tab navigation, plan population, and selection toggling
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from src.core.corrector import JSONCorrector
from src.core.models import CorrectionItem, CorrectionPlan, CorrectionReport
from src.core.parser import JSONLoader
from src.core.profile_manager import ProfileManager
from src.core.reporter import ReportGenerator
from src.gui.pages.corrector_page import CorrectorPage
from src.utils.file_io import read_text_with_encoding, write_text_atomic_ext


@pytest.fixture
def corrector() -> JSONCorrector:
    return JSONCorrector()


@pytest.fixture
def solar_profile() -> dict:
    mgr = ProfileManager()
    return mgr.load_profile("solar_inverter_profile.json")


# =============================================================================
# MODE 1: RULE-BASED CORRECTION TESTS
# =============================================================================

def test_type_coercion_numeric_string_to_integer(corrector: JSONCorrector):
    """Verify numeric strings are safely converted to integers when unambiguous."""
    val, ok = corrector.coerce_type("10016", "integer")
    assert ok is True
    assert val == 10016
    assert isinstance(val, int)

    # Negative integer string
    val, ok = corrector.coerce_type("-42", "integer")
    assert ok is True
    assert val == -42

    # Float string with zero fraction
    val, ok = corrector.coerce_type("2.0", "integer")
    assert ok is True
    assert val == 2
    assert isinstance(val, int)


def test_type_coercion_rejects_ambiguous_values(corrector: JSONCorrector):
    """Verify non-numeric or lossy values are never coerced (no guessing)."""
    # Text string
    val, ok = corrector.coerce_type("alpha", "integer")
    assert ok is False
    assert val == "alpha"

    # Float with non-zero decimal part (lossy)
    val, ok = corrector.coerce_type("2.75", "integer")
    assert ok is False
    assert val == "2.75"

    # Non-integer float
    val, ok = corrector.coerce_type(2.75, "integer")
    assert ok is False
    assert val == 2.75

    # Boolean is not integer
    val, ok = corrector.coerce_type(True, "integer")
    assert ok is False
    assert val is True


def test_type_coercion_boolean_and_number(corrector: JSONCorrector):
    """Verify boolean and number conversions."""
    # Booleans
    for true_val in ["true", "TRUE", "1", "yes", "on", 1]:
        val, ok = corrector.coerce_type(true_val, "boolean")
        assert ok is True and val is True

    for false_val in ["false", "FALSE", "0", "no", "off", 0]:
        val, ok = corrector.coerce_type(false_val, "boolean")
        assert ok is True and val is False

    val, ok = corrector.coerce_type("maybe", "boolean")
    assert ok is False

    # Numbers
    val, ok = corrector.coerce_type("3.1415", "number")
    assert ok is True
    assert abs(val - 3.1415) < 1e-6


def test_rule_based_plan_coerces_telemetry_types(corrector: JSONCorrector, solar_profile: dict):
    """Verify rule-based plan coerces numeric strings in parameter arrays."""
    doc = {
        "vdinterval": "5",  # String instead of int
        "table": 1,
        "parameters": [
            {
                "id": "1",
                "requestID": 1,
                "tagName": "GRID_VOLT",
                "dataType": "2",  # String instead of int
                "reg": "10016",   # String instead of int
                "mf": "1.0",      # String instead of float/number
            }
        ],
    }

    plan = corrector.build_rule_based_plan(doc, profile_data=solar_profile)
    coercions = [it for it in plan.items if it.action == "COERCE_TYPE"]

    assert any(c.field_name == "vdinterval" and c.corrected_value == 5 for c in coercions)
    assert any(c.field_name == "dataType" and c.corrected_value == 2 for c in coercions)
    assert any(c.field_name == "reg" and c.corrected_value == 10016 for c in coercions)
    assert any(c.field_name == "mf" and c.corrected_value == 1.0 for c in coercions)


def test_rule_based_plan_restores_trusted_defaults_only(corrector: JSONCorrector, solar_profile: dict):
    """Verify missing fields with trusted defaults are restored, while missing fields without defaults are flagged."""
    doc = {
        # "vdinterval" is missing (has trusted default 5)
        "table": 1,
        "parameters": [
            {
                "id": "1",
                "tagName": "GRID_FREQ",
                "dataType": 2,
                # "reg" is missing (REQUIRED, but has NO trusted default!)
                # "mf" is missing (RECOMMENDED, has trusted default 1.0)
                # "Alarm" is missing (RECOMMENDED, has trusted default 0)
            }
        ],
    }

    plan = corrector.build_rule_based_plan(doc, profile_data=solar_profile)

    restored_defaults = [it for it in plan.items if it.action == "RESTORE_DEFAULT_FIELD"]
    restored_fields = [it.field_name for it in restored_defaults]

    # Fields with trusted defaults are proposed for restoration
    assert "vdinterval" in restored_fields
    assert "mf" in restored_fields
    assert "Alarm" in restored_fields

    # Missing field without trusted default is NOT restored, but reported in unresolved issues
    assert "reg" not in restored_fields
    assert any("reg" in issue and "no configured trusted default" in issue for issue in plan.unresolved_issues)


def test_rule_based_plan_whitespace_and_normalization(corrector: JSONCorrector, solar_profile: dict):
    """Verify string whitespace trimming and formatting normalization."""
    doc = {
        "device": "  Solar Plant 01  ",
        "parameters": [
            {"id": " 1 ", "tagName": "  IS-VOLT  ", "dataType": 2, "reg": 10016}
        ],
    }

    plan = corrector.build_rule_based_plan(
        doc,
        profile_data=solar_profile,
        options={"trim_whitespace": True, "normalize_formatting": True},
    )

    trims = [it for it in plan.items if it.action == "TRIM_WHITESPACE"]
    assert len(trims) >= 2
    assert any(t.corrected_value == "Solar Plant 01" for t in trims)
    assert any(t.corrected_value == "IS-VOLT" for t in trims)

    assert any(it.action == "NORMALIZE_FORMAT" for it in plan.items)


def test_safety_invalid_json_syntax_not_auto_repaired(corrector: JSONCorrector, tmp_path: Path):
    """Critical safety check: Engine refuses to automatically repair invalid JSON syntax."""
    malformed_file = tmp_path / "corrupted.json"
    malformed_file.write_text('{"device": "Solar", "baudRate": 9600,}', encoding="utf-8")  # Dangling comma

    data, raw, enc, parse_err = JSONLoader.load_file_with_encoding(malformed_file)
    assert parse_err is not None

    # Plan cannot be safely built from None data
    plan = corrector.build_rule_based_plan(data, file_path=str(malformed_file))
    assert len(plan.items) == 0
    assert len(plan.unresolved_issues) > 0


# =============================================================================
# MODE 2: REFERENCE-BASED CORRECTION TESTS
# =============================================================================

@pytest.fixture
def sample_reference_data() -> dict:
    return {
        "vdinterval": 5,
        "table": 1,
        "plantName": "Plant Alpha",
        "parameters": [
            {
                "id": "1",
                "requestID": 1,
                "tagName": "GRID_VOLTAGE",
                "dataType": 2,
                "reg": 10016,
                "mf": 1.0,
                "Alarm": 0,
            },
            {
                "id": "2",
                "requestID": 1,
                "tagName": "GRID_CURRENT",
                "dataType": 2,
                "reg": 10017,
                "mf": 0.1,
                "Alarm": 0,
            },
            {
                "id": "3",
                "requestID": 2,
                "tagName": "GRID_FREQUENCY",
                "dataType": 4,
                "reg": 10018,
                "mf": 0.01,
                "Alarm": 0,
            },
        ],
    }


@pytest.fixture
def sample_modified_target_data() -> dict:
    return {
        "vdinterval": 10,  # Modified value (5 -> 10)
        "table": 1,
        "plantName": "Plant Alpha",
        "extraTopField": "Unwanted",  # Unwanted added field
        "parameters": [
            {
                "id": "1",
                "requestID": 1,
                "tagName": "GRID_VOLTAGE",
                "dataType": "2",  # Wrong data type (str instead of int)
                "reg": 10016,
                # "mf" is missing!
                "extraField": "Temp",  # Unwanted field
                "Alarm": 0,
            },
            {
                "id": "2",
                "requestID": 1,
                "tagName": "GRID_CURRENT",
                "dataType": 2,
                "reg": 10099,  # Modified register value!
                "mf": 0.1,
                "Alarm": 0,
            },
            # "GRID_FREQUENCY" (id 3) was completely DELETED!
            {
                "id": "99",
                "requestID": 9,
                "tagName": "NEW_UNKNOWN_PARAM",  # Unwanted added parameter!
                "dataType": 1,
                "reg": 20000,
            },
        ],
    }


def test_reference_based_detection_all_scenarios(
    corrector: JSONCorrector,
    sample_reference_data: dict,
    sample_modified_target_data: dict,
):
    """Verify Mode 2 detects all differences accurately:
    - Restoring missing fields
    - Restoring modified values
    - Recovering deleted parameter objects
    - Removing unwanted fields/objects (default unselected)
    - Correcting data types using reference values
    """
    plan = corrector.build_reference_based_plan(
        target_data=sample_modified_target_data,
        reference_data=sample_reference_data,
        matching_key="tagName",
    )

    actions = {it.action for it in plan.items}
    assert "RESTORE_VALUE" in actions
    assert "RESTORE_FIELD" in actions
    assert "RECOVER_OBJECT" in actions
    assert "REMOVE_UNWANTED_FIELD" in actions
    assert "REMOVE_UNWANTED_OBJECT" in actions
    assert "CORRECT_DATA_TYPE" in actions

    # 1. Restoring modified top value (vdinterval)
    top_mod = next(it for it in plan.items if it.path == "$.vdinterval")
    assert top_mod.action == "RESTORE_VALUE"
    assert top_mod.original_value == 10
    assert top_mod.corrected_value == 5
    assert top_mod.selected is True

    # 2. Correcting data type using reference (dataType in GRID_VOLTAGE)
    type_corr = next(
        it for it in plan.items
        if "GRID_VOLTAGE" in it.path and it.field_name == "dataType"
    )
    assert type_corr.action == "CORRECT_DATA_TYPE"
    assert type_corr.original_value == "2"
    assert type_corr.corrected_value == 2
    assert type_corr.selected is True

    # 3. Restoring missing field in parameter (mf in GRID_VOLTAGE)
    missing_field = next(
        it for it in plan.items
        if "GRID_VOLTAGE" in it.path and it.field_name == "mf"
    )
    assert missing_field.action == "RESTORE_FIELD"
    assert missing_field.original_value is None
    assert missing_field.corrected_value == 1.0
    assert missing_field.selected is True

    # 4. Restoring modified value in parameter (reg in GRID_CURRENT)
    mod_reg = next(
        it for it in plan.items
        if "GRID_CURRENT" in it.path and it.field_name == "reg"
    )
    assert mod_reg.action == "RESTORE_VALUE"
    assert mod_reg.original_value == 10099
    assert mod_reg.corrected_value == 10017
    assert mod_reg.selected is True

    # 5. Recovering deleted parameter object (GRID_FREQUENCY)
    rec_obj = next(
        it for it in plan.items
        if it.action == "RECOVER_OBJECT" and it.tag_name == "GRID_FREQUENCY"
    )
    assert rec_obj.corrected_value["tagName"] == "GRID_FREQUENCY"
    assert rec_obj.corrected_value["reg"] == 10018
    assert rec_obj.selected is True

    # 6. Removing unwanted fields (selected is False by default for safety!)
    unwanted_field = next(it for it in plan.items if it.field_name == "extraField")
    assert unwanted_field.action == "REMOVE_UNWANTED_FIELD"
    assert unwanted_field.selected is False

    unwanted_obj = next(it for it in plan.items if it.action == "REMOVE_UNWANTED_OBJECT")
    assert unwanted_obj.tag_name == "NEW_UNKNOWN_PARAM"
    assert unwanted_obj.selected is False


def test_reference_based_execution_preserves_unrelated_values(
    corrector: JSONCorrector,
    sample_reference_data: dict,
    sample_modified_target_data: dict,
):
    """Verify executing plan restores selected items while strictly preserving unrelated values."""
    plan = corrector.build_reference_based_plan(
        target_data=sample_modified_target_data,
        reference_data=sample_reference_data,
        matching_key="tagName",
    )

    # Apply only default selected items (unwanted fields not selected)
    corrected_data, _, report, err = corrector.apply_plan(
        original_data=sample_modified_target_data,
        plan=plan,
    )
    assert err is None
    assert report.total_applied > 0

    # 1. Modified value restored
    assert corrected_data["vdinterval"] == 5

    # 2. Type corrected
    volt_param = next(p for p in corrected_data["parameters"] if p["tagName"] == "GRID_VOLTAGE")
    assert volt_param["dataType"] == 2
    assert isinstance(volt_param["dataType"], int)

    # 3. Missing field restored
    assert volt_param["mf"] == 1.0

    # 4. Deleted parameter recovered
    tags = [p["tagName"] for p in corrected_data["parameters"]]
    assert "GRID_FREQUENCY" in tags

    # 5. Unrelated / unselected fields PRESERVED
    assert corrected_data["plantName"] == "Plant Alpha"
    assert "extraTopField" in corrected_data  # Unselected removal was preserved!
    assert volt_param["extraField"] == "Temp"  # Unselected removal was preserved!
    assert "NEW_UNKNOWN_PARAM" in tags         # Unselected removal was preserved!


def test_reference_based_explicit_removal_of_unwanted_fields(
    corrector: JSONCorrector,
    sample_reference_data: dict,
    sample_modified_target_data: dict,
):
    """Verify unwanted fields are removed when explicitly selected."""
    plan = corrector.build_reference_based_plan(
        target_data=sample_modified_target_data,
        reference_data=sample_reference_data,
        matching_key="tagName",
    )

    # Explicitly select removals
    for it in plan.items:
        if "REMOVE" in it.action:
            it.selected = True

    corrected_data, _, report, err = corrector.apply_plan(
        original_data=sample_modified_target_data,
        plan=plan,
    )
    assert err is None

    # Unwanted fields now removed
    assert "extraTopField" not in corrected_data
    volt_param = next(p for p in corrected_data["parameters"] if p["tagName"] == "GRID_VOLTAGE")
    assert "extraField" not in volt_param
    tags = [p["tagName"] for p in corrected_data["parameters"]]
    assert "NEW_UNKNOWN_PARAM" not in tags


def test_reference_ambiguity_protection(corrector: JSONCorrector):
    """Verify duplicate matching keys in target or reference trigger ambiguity safeguards."""
    ref = {
        "parameters": [
            {"tagName": "DUPLICATE_TAG", "reg": 1000},
            {"tagName": "DUPLICATE_TAG", "reg": 1001},
        ]
    }
    target = {
        "parameters": [
            {"tagName": "DUPLICATE_TAG", "reg": 9999},
        ]
    }

    plan = corrector.build_reference_based_plan(
        target_data=target,
        reference_data=ref,
        matching_key="tagName",
    )

    # Must NOT guess which record maps to which
    assert len(plan.items) == 0
    assert any("Ambiguous matching key" in issue for issue in plan.unresolved_issues)


# =============================================================================
# SAFETY REQUIREMENTS & FILE I/O TESTS
# =============================================================================

def test_safety_never_overwrites_automatically(corrector: JSONCorrector, tmp_path: Path):
    """Critical safety check: apply_plan refuses automatic overwrite without explicit overwrite=True."""
    target_file = tmp_path / "inverter_config.json"
    target_file.write_text('{"device": "Inv_01", "val": "10"}', encoding="utf-8")

    data = {"device": "Inv_01", "val": "10"}
    plan = CorrectionPlan(file_path=str(target_file))
    plan.items.append(
        CorrectionItem(
            path="$.val",
            action="COERCE_TYPE",
            original_value="10",
            corrected_value=10,
            reason="Convert string to int",
            selected=True,
        )
    )

    # Attempting to save to same file with overwrite=False
    _, _, report, err = corrector.apply_plan(
        original_data=data,
        plan=plan,
        save_path=target_file,
        overwrite=False,
    )
    assert err is not None
    assert "Safety check blocked automatic overwrite" in err
    # Original file is unmodified
    assert target_file.read_text(encoding="utf-8") == '{"device": "Inv_01", "val": "10"}'


def test_safety_creates_backup_when_overwriting(corrector: JSONCorrector, tmp_path: Path):
    """Verify automatic timestamped backup (.bak) is created when user explicitly overwrites."""
    target_file = tmp_path / "inverter_config.json"
    original_content = '{"device": "Inv_01", "val": "10"}'
    target_file.write_text(original_content, encoding="utf-8")

    data = {"device": "Inv_01", "val": "10"}
    plan = CorrectionPlan(file_path=str(target_file))
    plan.items.append(
        CorrectionItem(
            path="$.val",
            action="COERCE_TYPE",
            original_value="10",
            corrected_value=10,
            reason="Convert string to int",
            selected=True,
        )
    )

    _, _, report, err = corrector.apply_plan(
        original_data=data,
        plan=plan,
        save_path=target_file,
        overwrite=True,
    )
    assert err is None
    assert report.backup_file is not None

    bak_path = Path(report.backup_file)
    assert bak_path.exists()
    assert bak_path.suffix == ".bak"
    assert bak_path.read_text(encoding="utf-8") == original_content


def test_safety_preserves_file_encoding(corrector: JSONCorrector, tmp_path: Path):
    """Verify file encoding (UTF-8-SIG with BOM) is preserved when correcting."""
    bom_file = tmp_path / "config_with_bom.json"
    content = '{\n  "name": "Solar Meter \u00e9"\n}'
    # Write with utf-8-sig (BOM)
    with open(bom_file, "w", encoding="utf-8-sig") as f:
        f.write(content)

    data, raw, enc, err = JSONLoader.load_file_with_encoding(bom_file)
    assert err is None
    assert enc == "utf-8-sig"

    plan = CorrectionPlan(file_path=str(bom_file), encoding=enc)
    plan.items.append(
        CorrectionItem(
            path="$.vdinterval",
            action="RESTORE_DEFAULT_FIELD",
            original_value=None,
            corrected_value=5,
            reason="Restore default",
            selected=True,
        )
    )

    save_copy = tmp_path / "config_with_bom_corrected.json"
    corrector.apply_plan(
        original_data=data,
        plan=plan,
        save_path=save_copy,
        encoding=enc,
    )

    # Check that new file also has UTF-8 BOM
    with open(save_copy, "rb") as f:
        bytes_head = f.read(3)
    assert bytes_head == b"\xef\xbb\xbf"


# =============================================================================
# REPORT GENERATION & AUDITING TESTS
# =============================================================================

def test_report_generation_html_csv_json(corrector: JSONCorrector, tmp_path: Path):
    """Verify correction reports can be exported in HTML, CSV, and JSON formats."""
    report = CorrectionReport(
        target_file="test_inverter.json",
        reference_file="ref_inverter.json",
        mode="HYBRID",
        timestamp="2026-11-04 12:00:00",
        total_proposed=2,
        total_applied=1,
        total_rejected=1,
        applied_corrections=[
            CorrectionItem(
                path="$.parameters[0].dataType",
                action="COERCE_TYPE",
                original_value="2",
                corrected_value=2,
                reason="Convert numeric string to int",
                is_safe=True,
                applied=True,
                selected=True,
            )
        ],
        rejected_corrections=[
            CorrectionItem(
                path="$.parameters[0].extra",
                action="REMOVE_UNWANTED_FIELD",
                original_value="junk",
                corrected_value=None,
                reason="User rejected removal",
                is_safe=True,
                applied=False,
                selected=False,
            )
        ],
        unresolved_issues=["Duplicate tagName detected; manual review required."],
    )

    # HTML Export
    html_file = tmp_path / "report.html"
    ok, err = ReportGenerator.export_correction_report(report, html_file)
    assert ok and err is None
    html_text = html_file.read_text(encoding="utf-8")
    assert "COERCE_TYPE" in html_text
    assert "Duplicate tagName detected" in html_text

    # CSV Export
    csv_file = tmp_path / "report.csv"
    ok, err = ReportGenerator.export_correction_report(report, csv_file)
    assert ok and err is None
    csv_text = csv_file.read_text(encoding="utf-8")
    assert "COERCE_TYPE" in csv_text
    assert "APPLIED" in csv_text
    assert "REJECTED" in csv_text

    # JSON Export
    json_file = tmp_path / "report.json"
    ok, err = ReportGenerator.export_correction_report(report, json_file)
    assert ok and err is None
    data = json.loads(json_file.read_text(encoding="utf-8"))
    assert data["total_applied"] == 1
    assert data["total_rejected"] == 1


# =============================================================================
# GUI WIDGET TESTS
# =============================================================================

def test_corrector_page_gui(qtbot):
    """Verify CorrectorPage initializes, renders tabs, and generates preview plans."""
    page = CorrectorPage()
    qtbot.addWidget(page)
    page.show()

    # Tab switching
    assert page.tab_modes.count() == 2
    page.tab_modes.setCurrentIndex(1)
    assert page.tab_modes.currentIndex() == 1
    page.tab_modes.setCurrentIndex(0)
    assert page.tab_modes.currentIndex() == 0

    # Test Rule-Based plan generation in GUI
    dirty_doc = {
        "vdinterval": "5",
        "parameters": [
            {"id": " 1 ", "tagName": "ASN_32", "dataType": "2", "reg": 10016}
        ]
    }
    plan = page.corrector.build_rule_based_plan(dirty_doc)
    page.active_plan = plan
    page.target_data = dirty_doc
    page._populate_plan_table()

    assert page.table_plan.rowCount() > 0
    assert page.btn_save_copy.isEnabled()
    assert page.btn_overwrite.isEnabled()

    # Deselect all
    page._set_all_selected(False)
    assert not page.btn_save_copy.isEnabled()

    # Select all
    page._set_all_selected(True)
    assert page.btn_save_copy.isEnabled()

