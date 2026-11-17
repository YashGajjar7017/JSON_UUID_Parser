"""Comprehensive automated tests for the JSON Validation Engine."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from src.core.models import IssueSeverity, ValidationResult
from src.core.profile_manager import ProfileManager
from src.core.reporter import ReportGenerator
from src.core.validator import JSONValidator


@pytest.fixture
def validator() -> JSONValidator:
    return JSONValidator()


@pytest.fixture
def clean_solar_doc() -> dict:
    """Fixture providing a standard, clean solar meter/inverter config."""
    return {
        "vdinterval": 5,
        "table": 1,
        "parameters": [
            {
                "id": "1",
                "requestID": 1,
                "tagName": "IS-0-1---ASN_32",
                "dataType": 2,
                "reg": 10016,
                "mf": 1.0,
                "Alarm": 0,
                "High": 0.0,
                "Low": 0.0,
                "add": 0.0,
                "vd": 0,
            },
            {
                "id": "2",
                "requestID": 1,
                "tagName": "IS-0-1---ASN_33",
                "dataType": 2,
                "reg": 10017,
                "mf": 0.1,
                "Alarm": 0,
                "High": 500.0,
                "Low": 100.0,
                "add": 0.0,
                "vd": 0,
            },
        ],
    }


def test_clean_solar_configuration_passes(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario: Valid solar configuration passes with 0 errors."""
    result = validator.validate_data(clean_solar_doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is True
    assert result.error_count == 0
    assert result.total_checks > 10
    assert result.passed_checks == result.total_checks


def test_syntax_error_detection(validator: JSONValidator, tmp_path: Path):
    """Scenario 1: JSON syntax check catches trailing comma / invalid formatting."""
    bad_syntax_file = tmp_path / "bad_syntax.json"
    bad_syntax_file.write_text('{"vdinterval": 5, "table": 1, }', encoding="utf-8")

    result = validator.validate_file(bad_syntax_file, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert result.error_count == 1
    assert result.issues[0].code == "SYNTAX_ERROR"
    assert result.issues[0].line >= 1
    assert "syntax error" in result.issues[0].actual.lower() or "syntax" in result.issues[0].expected.lower()


def test_top_level_structure_check(validator: JSONValidator):
    """Scenario 2 & 3: Check top-level structure and missing required top-level fields."""
    # Root is list instead of object
    list_doc = [{"id": "1", "tagName": "T1"}]
    result = validator.validate_data(list_doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.code == "INVALID_ROOT_TYPE" for i in result.issues)

    # Missing parameters field
    missing_param_doc = {"vdinterval": 5, "table": 1}
    result = validator.validate_data(missing_param_doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.field == "parameters" and i.severity == IssueSeverity.ERROR for i in result.issues)


def test_parameters_must_be_array(validator: JSONValidator):
    """Scenario 3: Verify that 'parameters' is an array when using solar profile."""
    # parameters is a string or object
    bad_param_type_doc = {
        "vdinterval": 5,
        "table": 1,
        "parameters": "not_an_array",
    }
    result = validator.validate_data(bad_param_type_doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.code == "PARAMETERS_NOT_ARRAY" for i in result.issues)


def test_missing_parameter_required_fields(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 4 & 9: Identify missing mandatory parameter fields."""
    doc = copy.deepcopy(clean_solar_doc)
    # Remove mandatory 'dataType' and 'reg' from first parameter
    del doc["parameters"][0]["dataType"]
    del doc["parameters"][0]["reg"]

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.field == "parameters[0].dataType" and i.severity == IssueSeverity.ERROR for i in result.issues)
    assert any(i.field == "parameters[0].reg" and i.severity == IssueSeverity.ERROR for i in result.issues)


def test_field_data_types(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 5 & 11: Identify incorrect register and configuration data types."""
    doc = copy.deepcopy(clean_solar_doc)
    # reg should be int, passed string
    doc["parameters"][0]["reg"] = "10016"
    # dataType should be int, passed float
    doc["parameters"][0]["dataType"] = "2"
    # top-level vdinterval should be int, passed string
    doc["vdinterval"] = "five"

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False

    err_fields = [i.field for i in result.issues if i.severity == IssueSeverity.ERROR]
    assert "parameters[0].reg" in err_fields
    assert "parameters[0].dataType" in err_fields
    assert "vdinterval" in err_fields


def test_detect_duplicate_tag_names(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 6: Detect duplicate tagNames with exact parameter locations."""
    doc = copy.deepcopy(clean_solar_doc)
    # Assign duplicate tagName to parameter 2
    doc["parameters"][1]["tagName"] = doc["parameters"][0]["tagName"]

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False

    dup_issues = [i for i in result.issues if i.code == "DUPLICATE_TAGNAME"]
    assert len(dup_issues) >= 2  # Reported on both occurrences
    assert any("parameters[0].tagName" in i.field for i in dup_issues)
    assert any("parameters[1].tagName" in i.field for i in dup_issues)


def test_detect_duplicate_ids(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 7: Detect duplicate IDs."""
    doc = copy.deepcopy(clean_solar_doc)
    doc["parameters"][1]["id"] = doc["parameters"][0]["id"]  # Duplicate ID "1"

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.code == "DUPLICATE_ID" for i in result.issues)


def test_configurable_uniqueness_checks(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 8: Allow configurable uniqueness checks for other fields (e.g. requestID)."""
    mgr = ProfileManager()
    profile = copy.deepcopy(mgr.load_profile("solar_inverter_profile.json"))

    # Add 'requestID' to unique_fields in custom profile
    profile["rules"]["unique_fields"] = ["tagName", "id", "requestID"]
    mgr.save_profile("custom_unique_profile.json", profile)

    doc = copy.deepcopy(clean_solar_doc)
    # Both parameters share requestID = 1
    assert doc["parameters"][0]["requestID"] == doc["parameters"][1]["requestID"]

    result = validator.validate_data(doc, profile_name="custom_unique_profile.json")
    assert result.is_valid is False
    assert any(i.code == "DUPLICATE_REQUESTID" for i in result.issues)


def test_unexpected_parameters_detection(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 10: Identify unexpected parameters."""
    doc = copy.deepcopy(clean_solar_doc)
    doc["parameters"][0]["unknownExperimentalField"] = 12345

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    # Warning, not fatal error
    assert any(
        i.code == "UNEXPECTED_PARAMETER_FIELD" and i.severity == IssueSeverity.WARNING
        for i in result.issues
    )


def test_unexpected_null_values(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 12: Identify unexpected null values."""
    doc = copy.deepcopy(clean_solar_doc)
    doc["parameters"][0]["reg"] = None
    doc["parameters"][1]["tagName"] = None

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.field == "parameters[0].reg" and i.code == "UNEXPECTED_NULL" for i in result.issues)
    assert any(i.field == "parameters[1].tagName" and i.code == "UNEXPECTED_NULL" for i in result.issues)


def test_allowed_values_configuration(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario 13: Support configurable rules and allowed values."""
    doc = copy.deepcopy(clean_solar_doc)
    # Set dataType to 999 (not in [1, 2, 3, 4, 5, 6, 7, 8])
    doc["parameters"][0]["dataType"] = 999

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    assert result.is_valid is False
    assert any(i.code == "VALUE_NOT_ALLOWED" for i in result.issues)


def test_shared_registers_not_assumed_fatal_error(validator: JSONValidator, clean_solar_doc: dict):
    """Scenario IMPORTANT: Do not assume duplicate register addresses are always errors."""
    doc = copy.deepcopy(clean_solar_doc)
    # Both parameters read the same register address (e.g. multi-bit or multi-type)
    doc["parameters"][1]["reg"] = doc["parameters"][0]["reg"]

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")
    # Document remains valid because shared register is classified as INFO notice
    assert result.is_valid is True
    assert result.error_count == 0
    assert any(i.code == "SHARED_REGISTER_ADDRESS" and i.severity == IssueSeverity.INFO for i in result.issues)


def test_general_purpose_json_validation(validator: JSONValidator):
    """Verify general-purpose JSON file validation works with base_profile.json."""
    general_doc = {
        "appName": "WebPortal",
        "port": 8080,
        "enabled": True,
        "items": [{"id": 1, "name": "Alpha"}, {"id": 2, "name": "Beta"}],
    }
    result = validator.validate_data(general_doc, profile_name="base_profile.json")
    assert result.is_valid is True
    assert result.error_count == 0


def test_file_immutability_during_validation(validator: JSONValidator, tmp_path: Path, clean_solar_doc: dict):
    """Verify that original file on disk is NEVER modified during validation."""
    test_file = tmp_path / "immutable_test.json"
    original_text = json.dumps(clean_solar_doc, indent=2)
    test_file.write_text(original_text, encoding="utf-8")

    # Run validation multiple times
    res1 = validator.validate_file(test_file, profile_name="solar_inverter_profile.json")
    res2 = validator.validate_file(test_file, profile_name="solar_inverter_profile.json")

    after_text = test_file.read_text(encoding="utf-8")
    assert original_text == after_text


def test_reporting_export_csv_html_json(validator: JSONValidator, clean_solar_doc: dict, tmp_path: Path):
    """Verify that validation findings can be exported to CSV, HTML, and JSON."""
    doc = copy.deepcopy(clean_solar_doc)
    doc["parameters"][0]["reg"] = "invalid_string"

    result = validator.validate_data(doc, profile_name="solar_inverter_profile.json")

    csv_file = tmp_path / "report.csv"
    ok, err = ReportGenerator.export_report(result, csv_file)
    assert ok and csv_file.exists()
    assert "parameters[0].reg" in csv_file.read_text(encoding="utf-8")

    html_file = tmp_path / "report.html"
    ok, err = ReportGenerator.export_report(result, html_file)
    assert ok and html_file.exists()
    assert "Total Checks" in html_file.read_text(encoding="utf-8")

    json_file = tmp_path / "report.json"
    ok, err = ReportGenerator.export_report(result, json_file)
    assert ok and json_file.exists()
    assert '"total_checks"' in json_file.read_text(encoding="utf-8")


def test_validator_gui_workflow(qtbot, tmp_path: Path, clean_solar_doc: dict):
    """Verify GUI ValidatorPage workflow: file loading, table rendering, filtering, export."""
    from src.gui.pages.validator_page import ValidatorPage

    test_file = tmp_path / "gui_solar_test.json"
    test_file.write_text(json.dumps(clean_solar_doc, indent=2), encoding="utf-8")

    page = ValidatorPage()
    qtbot.addWidget(page)

    # Initial state
    assert page.btn_validate.isEnabled() is False

    # Load file
    page.file_selector.set_file_path(str(test_file))
    assert page.btn_validate.isEnabled() is True

    # Run validation
    page._run_validation()
    assert page.last_result is not None
    assert page.last_result.is_valid is True
    assert int(page.card_total.lbl_value.text()) > 0
    assert page.btn_export.isEnabled() is True
