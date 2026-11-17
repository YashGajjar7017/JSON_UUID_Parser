"""Complete, configurable JSON Validation Engine.

Supports both general-purpose JSON documents and industrial Solar Meter /
Inverter telemetry configurations with syntax, structural, type, and semantic validation.
"""

from __future__ import annotations

import collections
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from src.core.models import IssueSeverity, ValidationIssue, ValidationResult
from src.core.parser import JSONLoader
from src.core.profile_manager import ProfileManager
from src.utils.logger import get_logger

logger = get_logger(__name__)


class JSONValidator:
    """Core validation engine executing syntax, schema, and semantic checks."""

    def __init__(self, profile_manager: ProfileManager | None = None) -> None:
        self.profile_manager = profile_manager or ProfileManager()

    def validate_file(self, file_path: str | Path, profile_name: str | None = None) -> ValidationResult:
        """Validate a JSON file from disk without modifying the original file."""
        data, raw_text, parse_err = JSONLoader.load_file(file_path)
        if parse_err:
            issue = ValidationIssue(
                severity=IssueSeverity.ERROR,
                field="$",
                tag_name="-",
                expected="Valid JSON syntax",
                actual=f"Syntax error at line {parse_err.line}, col {parse_err.column}",
                description=parse_err.message,
                suggestion="Fix JSON syntax around the indicated line. Check for dangling commas, unclosed quotes, or mismatched braces.",
                line=parse_err.line,
                column=parse_err.column,
                code="SYNTAX_ERROR",
            )
            return ValidationResult(
                is_valid=False,
                file_path=str(file_path),
                profile_name=profile_name or "None",
                issues=[issue],
                total_checks=1,
                passed_checks=0,
            )

        return self.validate_data(
            data,
            raw_text=raw_text,
            file_path=str(file_path),
            profile_name=profile_name,
        )

    def validate_data(
        self,
        data: Any,
        raw_text: str = "",
        file_path: str = "",
        profile_name: str | None = None,
    ) -> ValidationResult:
        """Validate parsed JSON data against the specified profile."""
        active_profile_name = profile_name or "solar_inverter_profile.json"
        issues: List[ValidationIssue] = []
        total_checks = 0
        passed_checks = 0

        # Load profile
        profile_data: Dict[str, Any] = {}
        try:
            profile_data = self.profile_manager.load_profile(active_profile_name)
        except Exception as err:
            logger.warning("Could not load profile %s: %s", active_profile_name, err)
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    field="$",
                    tag_name="-",
                    expected="Available validation profile",
                    actual="Profile missing or corrupted",
                    description=f"Validation profile could not be loaded: {err}",
                    suggestion="Verify profile exists in profiles/ directory.",
                    code="PROFILE_MISSING",
                )
            )

        # 1. Syntax check counted as passed if we got parsed data
        total_checks += 1
        passed_checks += 1

        structure_spec = profile_data.get("structure", {})
        rules_spec = profile_data.get("rules", {})

        # 2. Validate Top-Level Structure
        top_checks, top_passed, top_issues = self._validate_top_level(data, structure_spec, raw_text)
        total_checks += top_checks
        passed_checks += top_passed
        issues.extend(top_issues)

        # 3. Validate Parameters Array if present or required
        param_checks, param_passed, param_issues = self._validate_parameters(
            data, structure_spec, rules_spec, raw_text
        )
        total_checks += param_checks
        passed_checks += param_passed
        issues.extend(param_issues)

        # 4. Configurable Uniqueness Checks (e.g. tagNames, IDs, requestIDs)
        uniq_checks, uniq_passed, uniq_issues = self._validate_uniqueness(
            data, structure_spec, rules_spec, raw_text
        )
        total_checks += uniq_checks
        passed_checks += uniq_passed
        issues.extend(uniq_issues)

        # 5. Shared Register Address Check (Informational / Warning, not error)
        reg_checks, reg_passed, reg_issues = self._check_shared_registers(
            data, structure_spec, rules_spec, raw_text
        )
        total_checks += reg_checks
        passed_checks += reg_passed
        issues.extend(reg_issues)

        is_valid = not any(i.severity == IssueSeverity.ERROR for i in issues)

        return ValidationResult(
            is_valid=is_valid,
            file_path=file_path,
            profile_name=active_profile_name,
            issues=issues,
            total_checks=total_checks,
            passed_checks=passed_checks,
        )

    def _validate_top_level(
        self,
        data: Any,
        structure: Dict[str, Any],
        raw_text: str,
    ) -> Tuple[int, int, List[ValidationIssue]]:
        """Validate root document types and required top-level fields."""
        checks = 0
        passed = 0
        issues: List[ValidationIssue] = []

        top_spec = structure.get("top_level", {})
        expected_type = top_spec.get("type", "object")

        # Type of root
        checks += 1
        if expected_type == "object" and not isinstance(data, dict):
            line, col = self._find_line_col(raw_text, "$")
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.ERROR,
                    field="$",
                    tag_name="-",
                    expected="JSON Object (dictionary)",
                    actual=type(data).__name__,
                    description="Root JSON configuration must be an object (enclosed in { ... }).",
                    suggestion="Wrap configuration in a top-level JSON object.",
                    line=line,
                    column=col,
                    code="INVALID_ROOT_TYPE",
                )
            )
            return checks, passed, issues

        passed += 1

        if not isinstance(data, dict):
            return checks, passed, issues

        # Check required top-level fields
        required_fields = top_spec.get("required", [])
        for field_name in required_fields:
            checks += 1
            if field_name not in data:
                line, col = self._find_line_col(raw_text, "$")
                issues.append(
                    ValidationIssue(
                        severity=IssueSeverity.ERROR,
                        field=field_name,
                        tag_name="-",
                        expected="Mandatory top-level field",
                        actual="Missing",
                        description=f"Missing required top-level field '{field_name}'.",
                        suggestion=f"Add '{field_name}' to the root configuration object.",
                        line=line,
                        column=col,
                        code="MISSING_TOP_FIELD",
                    )
                )
            else:
                passed += 1

        # Check recommended top-level fields
        recommended_fields = top_spec.get("recommended", [])
        for field_name in recommended_fields:
            checks += 1
            if field_name not in data:
                issues.append(
                    ValidationIssue(
                        severity=IssueSeverity.WARNING,
                        field=field_name,
                        tag_name="-",
                        expected=f"Recommended field '{field_name}'",
                        actual="Not specified",
                        description=f"Top-level parameter '{field_name}' is not specified.",
                        suggestion=f"Consider defining '{field_name}' (e.g. table number or interval) for complete configuration.",
                        code="RECOMMENDED_TOP_FIELD_MISSING",
                    )
                )
            else:
                passed += 1

        # Check top-level data types
        field_types = top_spec.get("field_types", {})
        for field_name, exp_t in field_types.items():
            if field_name in data:
                checks += 1
                val = data[field_name]
                if val is None:
                    line, col = self._find_line_col(raw_text, f'"{field_name}"')
                    issues.append(
                        ValidationIssue(
                            severity=IssueSeverity.ERROR,
                            field=field_name,
                            tag_name="-",
                            expected=f"Non-null {exp_t}",
                            actual="null",
                            description=f"Top-level field '{field_name}' has unexpected null value.",
                            suggestion=f"Provide a valid {exp_t} for '{field_name}'.",
                            line=line,
                            column=col,
                            code="NULL_NOT_ALLOWED",
                        )
                    )
                elif not self._check_type(val, exp_t):
                    line, col = self._find_line_col(raw_text, f'"{field_name}"')
                    issues.append(
                        ValidationIssue(
                            severity=IssueSeverity.ERROR,
                            field=field_name,
                            tag_name="-",
                            expected=str(exp_t),
                            actual=f"'{val}' ({type(val).__name__})",
                            description=f"Top-level field '{field_name}' has incorrect data type.",
                            suggestion=f"Change '{field_name}' to {exp_t}.",
                            line=line,
                            column=col,
                            code="INCORRECT_TYPE",
                        )
                    )
                else:
                    passed += 1

        return checks, passed, issues

    def _validate_parameters(
        self,
        data: Any,
        structure: Dict[str, Any],
        rules: Dict[str, Any],
        raw_text: str,
    ) -> Tuple[int, int, List[ValidationIssue]]:
        """Validate parameters array and individual parameter elements."""
        checks = 0
        passed = 0
        issues: List[ValidationIssue] = []

        param_spec = structure.get("parameters_array")
        if not param_spec:
            return checks, passed, issues

        field_name = param_spec.get("field_name", "parameters")
        is_required = param_spec.get("required", True)

        if not isinstance(data, dict):
            return checks, passed, issues

        if field_name not in data:
            if is_required:
                checks += 1
                issues.append(
                    ValidationIssue(
                        severity=IssueSeverity.ERROR,
                        field=field_name,
                        tag_name="-",
                        expected="Array of parameters",
                        actual="Missing",
                        description=f"Required parameters array '{field_name}' is missing.",
                        suggestion=f"Define '{field_name}' as a JSON array of parameter objects.",
                        code="MISSING_PARAMETERS_ARRAY",
                    )
                )
            return checks, passed, issues

        param_list = data[field_name]

        # Verify that parameters is an array
        checks += 1
        if not isinstance(param_list, list):
            line, col = self._find_line_col(raw_text, f'"{field_name}"')
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.ERROR,
                    field=field_name,
                    tag_name="-",
                    expected="Array (list)",
                    actual=type(param_list).__name__,
                    description=f"'{field_name}' must be a JSON array, but got {type(param_list).__name__}.",
                    suggestion=f"Format '{field_name}' as a list: [ {{ ... }} ].",
                    line=line,
                    column=col,
                    code="PARAMETERS_NOT_ARRAY",
                )
            )
            return checks, passed, issues

        passed += 1

        # Check minimum items
        min_items = param_spec.get("min_items", 1)
        checks += 1
        if len(param_list) < min_items:
            issues.append(
                ValidationIssue(
                    severity=IssueSeverity.WARNING,
                    field=field_name,
                    tag_name="-",
                    expected=f"At least {min_items} parameter(s)",
                    actual=f"{len(param_list)} items",
                    description=f"'{field_name}' array is empty. No registers or telemetry parameters defined.",
                    suggestion="Add parameter items to the array.",
                    code="EMPTY_PARAMETERS_ARRAY",
                )
            )
        else:
            passed += 1

        # Schema rules for each parameter item
        req_fields = param_spec.get("required_fields", ["id", "tagName", "dataType", "reg"])
        rec_fields = param_spec.get("recommended_fields", [])
        field_types = param_spec.get("field_types", {})
        disallow_null = set(param_spec.get("disallow_null", ["id", "tagName", "dataType", "reg"]))
        allowed_values = param_spec.get("allowed_values", {})
        warn_unexpected = param_spec.get("warn_on_unexpected_fields", True)

        known_fields = set(req_fields) | set(rec_fields) | set(field_types.keys()) | set(allowed_values.keys())

        for idx, item in enumerate(param_list):
            item_path = f"{field_name}[{idx}]"

            if not isinstance(item, dict):
                checks += 1
                issues.append(
                    ValidationIssue(
                        severity=IssueSeverity.ERROR,
                        field=item_path,
                        tag_name=f"Item #{idx + 1}",
                        expected="JSON Object",
                        actual=type(item).__name__,
                        description=f"Item at {item_path} must be a JSON object.",
                        suggestion="Ensure each entry in the array is an object: { ... }.",
                        code="INVALID_PARAMETER_OBJECT",
                    )
                )
                continue

            # Identify TagName for human reporting
            tag_name = str(item.get("tagName") or item.get("tag_name") or item.get("name") or item.get("id") or f"Item #{idx + 1}")

            # 1. Check Required Parameter Fields
            for rf in req_fields:
                checks += 1
                if rf not in item:
                    line, col = self._find_line_col(raw_text, tag_name)
                    issues.append(
                        ValidationIssue(
                            severity=IssueSeverity.ERROR,
                            field=f"{item_path}.{rf}",
                            tag_name=tag_name,
                            expected=f"Mandatory field '{rf}'",
                            actual="Missing",
                            description=f"Parameter '{tag_name}' is missing mandatory field '{rf}'.",
                            suggestion=f"Add '{rf}' to parameter {tag_name}.",
                            line=line,
                            column=col,
                            code="MISSING_PARAMETER_FIELD",
                        )
                    )
                else:
                    passed += 1

            # 2. Check Recommended Parameter Fields
            for rcf in rec_fields:
                checks += 1
                if rcf not in item:
                    issues.append(
                        ValidationIssue(
                            severity=IssueSeverity.WARNING,
                            field=f"{item_path}.{rcf}",
                            tag_name=tag_name,
                            expected=f"Recommended field '{rcf}'",
                            actual="Not specified",
                            description=f"Parameter '{tag_name}' does not specify recommended field '{rcf}'.",
                            suggestion=f"Consider defining '{rcf}' (e.g. default 0 or 1.0) for standard telemetry handling.",
                            code="RECOMMENDED_FIELD_MISSING",
                        )
                    )
                else:
                    passed += 1

            # 3. Check Unexpected Fields
            if warn_unexpected:
                for k in item.keys():
                    if k not in known_fields:
                        checks += 1
                        line, col = self._find_line_col(raw_text, f'"{k}"')
                        issues.append(
                            ValidationIssue(
                                severity=IssueSeverity.WARNING,
                                field=f"{item_path}.{k}",
                                tag_name=tag_name,
                                expected="Standard parameter property",
                                actual=f"Unexpected field '{k}'",
                                description=f"Parameter '{tag_name}' contains unrecognized field '{k}'.",
                                suggestion=f"Verify if '{k}' is valid for this device configuration profile.",
                                line=line,
                                column=col,
                                code="UNEXPECTED_PARAMETER_FIELD",
                            )
                        )

            # 4. Check Data Types, Nulls, and Allowed Values
            for k, val in item.items():
                field_full_path = f"{item_path}.{k}"

                # Null checks
                if val is None:
                    checks += 1
                    if k in disallow_null or not rules.get("allow_null_fields", False):
                        line, col = self._find_line_col(raw_text, f'"{k}"')
                        exp_str = f"Non-null {field_types.get(k, 'value')}"
                        issues.append(
                            ValidationIssue(
                                severity=IssueSeverity.ERROR,
                                field=field_full_path,
                                tag_name=tag_name,
                                expected=exp_str,
                                actual="null",
                                description=f"Field '{k}' in parameter '{tag_name}' cannot be null.",
                                suggestion=f"Provide a valid non-null value for '{k}'.",
                                line=line,
                                column=col,
                                code="UNEXPECTED_NULL",
                            )
                        )
                    else:
                        passed += 1
                    continue

                # Type checks
                type_valid = True
                if k in field_types:
                    expected_t = field_types[k]
                    checks += 1
                    if not self._check_type(val, expected_t):
                        type_valid = False
                        line, col = self._find_line_col(raw_text, str(val))
                        issues.append(
                            ValidationIssue(
                                severity=IssueSeverity.ERROR,
                                field=field_full_path,
                                tag_name=tag_name,
                                expected=str(expected_t),
                                actual=f"'{val}' ({type(val).__name__})",
                                description=f"Field '{k}' in parameter '{tag_name}' has incorrect data type.",
                                suggestion=f"Convert '{k}' value from {type(val).__name__} to {expected_t}.",
                                line=line,
                                column=col,
                                code="INCORRECT_REGISTER_DATA_TYPE",
                            )
                        )
                    else:
                        passed += 1

                # Allowed values checks (e.g. dataType in [1, 2, 3, 4, 5, 6, 7, 8])
                if k in allowed_values and type_valid:
                    valid_options = allowed_values[k]
                    checks += 1
                    if val not in valid_options:
                        line, col = self._find_line_col(raw_text, str(val))
                        issues.append(
                            ValidationIssue(
                                severity=IssueSeverity.ERROR,
                                field=field_full_path,
                                tag_name=tag_name,
                                expected=f"One of {valid_options}",
                                actual=str(val),
                                description=f"Value {val} for field '{k}' is not among allowed options.",
                                suggestion=f"Choose a valid value from {valid_options}.",
                                line=line,
                                column=col,
                                code="VALUE_NOT_ALLOWED",
                            )
                        )
                    else:
                        passed += 1

        return checks, passed, issues

    def _validate_uniqueness(
        self,
        data: Any,
        structure: Dict[str, Any],
        rules: Dict[str, Any],
        raw_text: str,
    ) -> Tuple[int, int, List[ValidationIssue]]:
        """Perform configurable uniqueness checks across parameters."""
        checks = 0
        passed = 0
        issues: List[ValidationIssue] = []

        if not isinstance(data, dict):
            return checks, passed, issues

        param_field_name = structure.get("parameters_array", {}).get("field_name", "parameters")
        param_list = data.get(param_field_name)
        if not isinstance(param_list, list):
            return checks, passed, issues

        unique_fields: List[str] = rules.get("unique_fields", ["tagName", "id"])

        for uf in unique_fields:
            checks += 1
            occurrences: Dict[Any, List[Tuple[int, str, str]]] = collections.defaultdict(list)

            for idx, item in enumerate(param_list):
                if isinstance(item, dict) and uf in item:
                    val = item[uf]
                    tag = str(item.get("tagName") or item.get("id") or f"Item #{idx + 1}")
                    occurrences[val].append((idx, tag, f"{param_field_name}[{idx}].{uf}"))

            has_duplicate = False
            for val, occ_list in occurrences.items():
                if len(occ_list) > 1:
                    has_duplicate = True
                    for occ_idx, occ_tag, occ_path in occ_list:
                        others = [f"Param '{o[1]}' (index {o[0]})" for o in occ_list if o[0] != occ_idx]
                        line, col = self._find_line_col(raw_text, f'"{val}"')
                        issues.append(
                            ValidationIssue(
                                severity=IssueSeverity.ERROR,
                                field=occ_path,
                                tag_name=occ_tag,
                                expected=f"Globally unique '{uf}'",
                                actual=f"Duplicate value '{val}' ({len(occ_list)} occurrences)",
                                description=f"Duplicate {uf} '{val}' detected. Also used by: {', '.join(others)}.",
                                suggestion=f"Assign a unique '{uf}' to each parameter.",
                                line=line,
                                column=col,
                                code=f"DUPLICATE_{uf.upper()}",
                            )
                        )

            if not has_duplicate:
                passed += 1

        return checks, passed, issues

    def _check_shared_registers(
        self,
        data: Any,
        structure: Dict[str, Any],
        rules: Dict[str, Any],
        raw_text: str,
    ) -> Tuple[int, int, List[ValidationIssue]]:
        """Identify shared register addresses without treating them as errors."""
        checks = 0
        passed = 0
        issues: List[ValidationIssue] = []

        check_mode = rules.get("check_duplicate_registers", "INFO")
        if check_mode in (False, "NONE", "none"):
            return checks, passed, issues

        if not isinstance(data, dict):
            return checks, passed, issues

        param_field_name = structure.get("parameters_array", {}).get("field_name", "parameters")
        param_list = data.get(param_field_name)
        if not isinstance(param_list, list):
            return checks, passed, issues

        checks += 1
        reg_map: Dict[Any, List[Tuple[int, str, str]]] = collections.defaultdict(list)

        for idx, item in enumerate(param_list):
            if isinstance(item, dict) and "reg" in item:
                reg_val = item["reg"]
                tag = str(item.get("tagName") or item.get("id") or f"Item #{idx + 1}")
                reg_map[reg_val].append((idx, tag, f"{param_field_name}[{idx}].reg"))

        severity = IssueSeverity.INFO if str(check_mode).upper() == "INFO" else IssueSeverity.WARNING

        for reg_val, occ_list in reg_map.items():
            if len(occ_list) > 1:
                for occ_idx, occ_tag, occ_path in occ_list:
                    other_params = [f"Param '{o[1]}' (index {o[0]})" for o in occ_list if o[0] != occ_idx]
                    line, col = self._find_line_col(raw_text, str(reg_val))
                    issues.append(
                        ValidationIssue(
                            severity=severity,
                            field=occ_path,
                            tag_name=occ_tag,
                            expected="Unique register address (optional)",
                            actual=f"Shared address {reg_val} with {', '.join(other_params)}",
                            description=f"Register address {reg_val} is shared with [{', '.join(other_params)}]. Note: Sharing addresses is valid in Modbus for multi-field or bitmask telemetry.",
                            suggestion="Verify with equipment register map whether sharing this register address is intended.",
                            line=line,
                            column=col,
                            code="SHARED_REGISTER_ADDRESS",
                        )
                    )

        passed += 1
        return checks, passed, issues

    @staticmethod
    def _check_type(value: Any, expected: str | List[str]) -> bool:
        """Validate value type, correctly distinguishing Python bool from int."""
        if isinstance(expected, list):
            return any(JSONValidator._check_type(value, t) for t in expected)

        if expected == "integer":
            return isinstance(value, int) and not isinstance(value, bool)
        if expected in ("number", "float"):
            return (isinstance(value, (int, float))) and not isinstance(value, bool)
        if expected == "string":
            return isinstance(value, str)
        if expected == "boolean":
            return isinstance(value, bool)
        if expected == "array":
            return isinstance(value, list)
        if expected == "object":
            return isinstance(value, dict)
        return True

    @staticmethod
    def _find_line_col(raw_text: str, token: str) -> Tuple[int, int]:
        """Locate approximate line and column for a token in the raw JSON text."""
        if not raw_text or not token:
            return 1, 1

        idx = raw_text.find(token)
        if idx == -1:
            return 1, 1

        prefix = raw_text[:idx]
        lines = prefix.split("\n")
        line = len(lines)
        col = len(lines[-1]) + 1
        return line, col
