"""Comprehensive smoke and unit tests for JSON Config Doctor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from src.core.comparator import JSONComparator
from src.core.corrector import JSONCorrector
from src.core.models import DiffType, IssueSeverity
from src.core.parser import JSONLoader
from src.core.profile_manager import ProfileManager
from src.core.validator import JSONValidator
from src.gui.main_window import MainWindow


def test_profile_manager():
    """Verify built-in profiles exist and load correctly."""
    mgr = ProfileManager()
    profiles = mgr.list_profiles()
    assert "solar_inverter_profile.json" in profiles
    assert "base_profile.json" in profiles

    solar_data = mgr.load_profile("solar_inverter_profile.json")
    assert solar_data["profile_type"] == "solar_inverter"
    assert "structure" in solar_data


def test_json_parser_syntax():
    """Verify syntax checking with exact line/col tracking."""
    valid_json = '{"device": "Inverter_01", "baudRate": 9600}'
    data, err = JSONLoader.parse_string(valid_json)
    assert err is None
    assert data["baudRate"] == 9600

    malformed_json = '{"device": "Inverter_01", "baudRate": 9600,}'  # Trailing comma
    data, err = JSONLoader.parse_string(malformed_json)
    assert err is not None
    assert err.line == 1
    assert "trailing comma" in err.message.lower() or "syntax error" in err.message.lower()


def test_validator_detects_schema_and_semantic_errors(validator: JSONValidator):
    """Verify validator catches missing fields and duplicate tagNames in solar configurations."""
    solar_doc = {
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
            },
            {
                "id": "2",
                "requestID": 1,
                "tagName": "GRID_VOLTAGE",  # Duplicate tagName!
                "dataType": 2,
                "reg": 10017,
                "mf": 1.0,
            },
        ],
    }

    result = validator.validate_data(solar_doc, profile_name="solar_inverter_profile.json")
    assert not result.is_valid
    assert any(i.code == "DUPLICATE_TAGNAME" for i in result.issues)


def test_comparator_detects_differences():
    """Verify comparator highlights differences cleanly."""
    ref = {
        "baudRate": 9600,
        "parity": "None",
        "slaveId": 1,
        "registers": [{"registerId": 1, "tagName": "POWER"}],
    }
    target = {
        "baudRate": 19200,  # Modified
        "slaveId": 1,
        "newParam": True,   # Added
        "registers": [{"registerId": 1, "tagName": "POWER"}, {"registerId": 2, "tagName": "ENERGY"}],
    }

    comp = JSONComparator()
    result = comp.compare_data(ref, target)

    assert result.modified_count >= 1
    assert result.added_count >= 1
    assert any(d.path == "$.baudRate" and d.diff_type == DiffType.MODIFIED for d in result.diffs)


def test_corrector_type_coercion_and_whitespace():
    """Verify corrector safely casts types and trims whitespace."""
    corrector = JSONCorrector()

    # Type coercion tests
    val, ok = corrector.coerce_type("9600", "integer")
    assert ok and val == 9600

    val, ok = corrector.coerce_type("true", "boolean")
    assert ok and val is True

    # Bad coercion should be rejected
    val, ok = corrector.coerce_type("abc", "integer")
    assert not ok and val == "abc"

    # Whitespace trimming plan
    dirty_doc = {"device": "  Solar Inverter  ", "registers": ["  VOLT  "]}
    plan = corrector.build_plan(dirty_doc)
    assert len(plan.items) == 2
    assert plan.items[0].corrected_value == "Solar Inverter"


def test_gui_navigation(qtbot):
    """Verify MainWindow initializes and navigates smoothly between all pages."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    pages = ["dashboard", "validator", "comparator", "corrector", "rules", "reports", "settings"]
    for page_id in pages:
        window.navigate_to(page_id)
        assert window.stack.currentIndex() == window._page_indices[page_id]
        assert window._nav_buttons[page_id].isChecked()
