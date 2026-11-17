"""Automated tests for the JSON Comparison Engine."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from src.core.comparator import JSONComparator
from src.core.models import ComparisonResult, DiffType
from src.core.reporter import ReportGenerator


@pytest.fixture
def comparator() -> JSONComparator:
    return JSONComparator()


@pytest.fixture
def solar_ref() -> dict:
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
            },
            {
                "id": "2",
                "requestID": 1,
                "tagName": "IS-0-1---ASN_33",
                "dataType": 2,
                "reg": 10017,
                "mf": 0.1,
            },
            {
                "id": "3",
                "requestID": 2,
                "tagName": "IS-0-1---ASN_34",
                "dataType": 4,
                "reg": 10018,
                "mf": 0.01,
            },
        ],
    }


def test_identical_configurations_are_unchanged(comparator: JSONComparator, solar_ref: dict):
    """Verify identical files produce UNCHANGED diffs with zero modifications."""
    target = copy.deepcopy(solar_ref)
    result = comparator.compare_data(solar_ref, target, matching_key="tagName", include_unchanged=True)

    assert result.total_compared > 0
    assert result.unchanged_count == result.total_compared
    assert result.changes_count == 0
    assert result.modified_count == 0
    assert result.missing_count == 0
    assert result.added_count == 0


def test_top_level_value_modifications(comparator: JSONComparator, solar_ref: dict):
    """Verify top-level configuration values are compared properly."""
    target = copy.deepcopy(solar_ref)
    target["vdinterval"] = 15  # Modified
    target["newHeader"] = "SolarPlant"  # Added
    del target["table"]  # Missing in target

    result = comparator.compare_data(solar_ref, target, matching_key="tagName")

    diff_map = {d.field: d for d in result.diffs}
    assert "vdinterval" in diff_map
    assert diff_map["vdinterval"].diff_type == DiffType.MODIFIED
    assert diff_map["vdinterval"].ref_value == 5
    assert diff_map["vdinterval"].target_value == 15

    assert "newHeader" in diff_map
    assert diff_map["newHeader"].diff_type == DiffType.ADDED

    assert "table" in diff_map
    assert diff_map["table"].diff_type == DiffType.MISSING


def test_parameter_field_modifications(comparator: JSONComparator, solar_ref: dict):
    """Verify all fields of matching parameters are compared."""
    target = copy.deepcopy(solar_ref)
    # Modify dataType and reg on parameter ASN_32
    target["parameters"][0]["dataType"] = 4
    target["parameters"][0]["reg"] = 10020

    result = comparator.compare_data(solar_ref, target, matching_key="tagName")

    param_mods = [d for d in result.diffs if d.tag_name == "IS-0-1---ASN_32" and d.diff_type == DiffType.MODIFIED]
    mod_fields = {d.field for d in param_mods}
    assert "parameters.dataType" in mod_fields
    assert "parameters.reg" in mod_fields


def test_detect_missing_and_added_parameters(comparator: JSONComparator, solar_ref: dict):
    """Verify missing and additional parameters are accurately classified."""
    target = copy.deepcopy(solar_ref)
    # Remove parameter ASN_34
    del target["parameters"][2]
    # Add parameter ASN_35
    target["parameters"].append({
        "id": "4",
        "requestID": 3,
        "tagName": "IS-0-1---ASN_35",
        "dataType": 2,
        "reg": 10025,
        "mf": 1.0,
    })

    result = comparator.compare_data(solar_ref, target, matching_key="tagName")

    assert result.missing_count >= 1
    assert result.added_count >= 1

    missing_tags = {d.tag_name for d in result.diffs if d.diff_type == DiffType.MISSING}
    added_tags = {d.tag_name for d in result.diffs if d.diff_type == DiffType.ADDED}

    assert "IS-0-1---ASN_34" in missing_tags
    assert "IS-0-1---ASN_35" in added_tags


def test_detect_duplicate_matching_keys_as_ambiguous(comparator: JSONComparator, solar_ref: dict):
    """Verify duplicate matching keys are flagged as AMBIGUOUS requiring manual review."""
    target = copy.deepcopy(solar_ref)
    # Duplicate tagName IS-0-1---ASN_32 in target
    target["parameters"].append({
        "id": "99",
        "requestID": 1,
        "tagName": "IS-0-1---ASN_32",  # Duplicate key!
        "dataType": 2,
        "reg": 10099,
        "mf": 1.0,
    })

    result = comparator.compare_data(solar_ref, target, matching_key="tagName")

    ambiguous_items = [d for d in result.diffs if d.diff_type == DiffType.AMBIGUOUS]
    assert len(ambiguous_items) >= 1
    assert any(d.tag_name == "IS-0-1---ASN_32" for d in ambiguous_items)
    assert "Ambiguous" in ambiguous_items[0].details


def test_detect_invalid_structures(comparator: JSONComparator, solar_ref: dict):
    """Verify non-object elements inside parameter list are flagged as INVALID."""
    target = copy.deepcopy(solar_ref)
    # Add scalar invalid element inside parameters array
    target["parameters"].append("CorruptedStringInsteadOfObject")

    result = comparator.compare_data(solar_ref, target, matching_key="tagName")

    invalid_items = [d for d in result.diffs if d.diff_type == DiffType.INVALID]
    assert len(invalid_items) >= 1
    assert any("CorruptedStringInsteadOfObject" in str(d.target_value) for d in invalid_items)


def test_uuid_configuration_comparison(comparator: JSONComparator):
    """Verify comparison using UUID as configurable matching key."""
    ref_uuid_config = {
        "services": [
            {
                "uuid": "11111111-2222-3333-4444-555555555555",
                "name": "AuthService",
                "port": 8000,
            },
            {
                "uuid": "66666666-7777-8888-9999-000000000000",
                "name": "PaymentService",
                "port": 8001,
            },
        ]
    }

    target_uuid_config = {
        "services": [
            {
                "uuid": "11111111-2222-3333-4444-555555555555",
                "name": "AuthService",
                "port": 8080,  # Modified port
            },
            {
                "uuid": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",  # Newly added service
                "name": "AnalyticsService",
                "port": 8002,
            },
        ]
    }

    result = comparator.compare_data(
        ref_uuid_config,
        target_uuid_config,
        matching_key="uuid",
    )

    assert result.matching_key == "uuid"
    assert result.modified_count >= 1
    assert result.missing_count >= 1
    assert result.added_count >= 1

    # Check port modification identified by UUID
    mod_item = next(d for d in result.diffs if d.tag_name == "11111111-2222-3333-4444-555555555555" and d.diff_type == DiffType.MODIFIED)
    assert mod_item.field == "services.port"
    assert mod_item.ref_value == 8000
    assert mod_item.target_value == 8080


def test_source_files_immutability(comparator: JSONComparator, tmp_path: Path, solar_ref: dict):
    """Verify that neither Reference nor Target source files are modified during comparison."""
    file_ref = tmp_path / "ref.json"
    file_target = tmp_path / "target.json"

    ref_text = json.dumps(solar_ref, indent=2)
    target_data = copy.deepcopy(solar_ref)
    target_data["vdinterval"] = 20
    target_text = json.dumps(target_data, indent=2)

    file_ref.write_text(ref_text, encoding="utf-8")
    file_target.write_text(target_text, encoding="utf-8")

    comparator.compare_files(file_ref, file_target, matching_key="tagName")

    # Content on disk must be byte-for-byte identical
    assert file_ref.read_text(encoding="utf-8") == ref_text
    assert file_target.read_text(encoding="utf-8") == target_text


def test_comparison_report_export(comparator: JSONComparator, solar_ref: dict, tmp_path: Path):
    """Verify export of comparison results to CSV, HTML, and JSON."""
    target = copy.deepcopy(solar_ref)
    target["vdinterval"] = 12

    result = comparator.compare_data(solar_ref, target, matching_key="tagName")

    csv_path = tmp_path / "diff.csv"
    ok, err = ReportGenerator.export_comparison_report(result, csv_path)
    assert ok and csv_path.exists()
    assert "Difference Status" in csv_path.read_text(encoding="utf-8")

    html_path = tmp_path / "diff.html"
    ok, err = ReportGenerator.export_comparison_report(result, html_path)
    assert ok and html_path.exists()
    assert "Total Fields Compared" in html_path.read_text(encoding="utf-8")

    json_path = tmp_path / "diff.json"
    ok, err = ReportGenerator.export_comparison_report(result, json_path)
    assert ok and json_path.exists()
    assert '"total_compared"' in json_path.read_text(encoding="utf-8")


def test_comparator_gui_workflow(qtbot, tmp_path: Path, solar_ref: dict):
    """Verify ComparatorPage GUI workflow with pytest-qt."""
    from src.gui.pages.comparator_page import ComparatorPage

    file_ref = tmp_path / "ref_gui.json"
    file_target = tmp_path / "target_gui.json"

    file_ref.write_text(json.dumps(solar_ref, indent=2), encoding="utf-8")
    target_data = copy.deepcopy(solar_ref)
    target_data["vdinterval"] = 99
    file_target.write_text(json.dumps(target_data, indent=2), encoding="utf-8")

    page = ComparatorPage()
    qtbot.addWidget(page)

    # Initial state
    assert page.btn_compare.isEnabled() is False

    # Select both files
    page.selector_ref.set_file_path(str(file_ref))
    page.selector_target.set_file_path(str(file_target))
    assert page.btn_compare.isEnabled() is True

    # Run comparison
    page._run_comparison()
    assert page.last_result is not None
    assert page.table_diffs.rowCount() > 0
    assert page.btn_export.isEnabled() is True
    assert int(page.card_total.lbl_value.text()) > 0

