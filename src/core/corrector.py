"""Complete, safe Auto-Correction Engine for JSON configurations.

Provides two deterministic correction modes:
1. Mode 1: Rule-Based Correction
   - Unambiguous type coercion (numeric strings to integers, floats to ints, etc.)
   - Restoration of missing fields using trusted defaults
   - Document whitespace trimming
   - Formatting normalization
   - Strict safety: Never guesses for ambiguous values or unparseable syntax

2. Mode 2: Reference-Based Correction
   - Granular difference detection against a trusted golden reference
   - Restoring missing fields
   - Restoring modified values
   - Recovering deleted parameter objects
   - Removing unwanted fields when explicitly selected
   - Correcting data types using reference values
   - Preservation of all unrelated values
   - Protection against ambiguous duplicate keys
"""

from __future__ import annotations

import collections
import copy
import datetime
import json
import math
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from src.core.exceptions import CorrectionError
from src.core.models import CorrectionItem, CorrectionPlan, CorrectionReport
from src.core.parser import JSONLoader
from src.utils.file_io import read_text_with_encoding, write_text_atomic_ext
from src.utils.logger import get_logger

logger = get_logger(__name__)


class JSONCorrector:
    """Produces, previews, and executes safe, deterministic JSON correction plans."""

    @staticmethod
    def coerce_type(val: Any, target_type: str | List[str]) -> Tuple[Any, bool]:
        """Safely coerce a value to the target type if unambiguous.

        Returns:
            (coerced_value, is_success)
        """
        # Handle union of allowed types (e.g. ["string", "integer"])
        if isinstance(target_type, list):
            for t in target_type:
                if JSONCorrector.matches_type(val, t):
                    return val, True
            for t in target_type:
                coerced, ok = JSONCorrector.coerce_type(val, t)
                if ok:
                    return coerced, True
            return val, False

        # Target: integer
        if target_type == "integer":
            if isinstance(val, bool):
                return val, False
            if isinstance(val, int):
                return val, True
            if isinstance(val, float):
                if val.is_integer() and not math.isnan(val) and not math.isinf(val):
                    return int(val), True
                return val, False
            if isinstance(val, str):
                s = val.strip()
                # Pure integer string like "42", "-15", "+7"
                if re.fullmatch(r"[-+]?\d+", s):
                    try:
                        return int(s), True
                    except ValueError:
                        return val, False
                # Float string with zero fraction like "42.0"
                if re.fullmatch(r"[-+]?\d+\.0+", s):
                    try:
                        return int(float(s)), True
                    except ValueError:
                        return val, False
            return val, False

        # Target: number / float
        if target_type in ("number", "float"):
            if isinstance(val, bool):
                return val, False
            if isinstance(val, (int, float)):
                return val, True
            if isinstance(val, str):
                s = val.strip()
                if re.fullmatch(r"[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d+)?", s):
                    try:
                        num = float(s)
                        if not math.isnan(num) and not math.isinf(num):
                            return num, True
                    except ValueError:
                        return val, False
            return val, False

        # Target: boolean
        if target_type == "boolean":
            if isinstance(val, bool):
                return val, True
            if isinstance(val, str):
                lower = val.strip().lower()
                if lower in ("true", "1", "yes", "t", "on"):
                    return True, True
                if lower in ("false", "0", "no", "f", "off"):
                    return False, True
            if isinstance(val, int) and not isinstance(val, bool):
                if val == 1:
                    return True, True
                if val == 0:
                    return False, True
            return val, False

        # Target: string
        if target_type == "string":
            if isinstance(val, str):
                return val, True
            if isinstance(val, (int, float, bool)):
                return str(val), True
            return val, False

        return val, False

    @staticmethod
    def matches_type(val: Any, expected_type: str | List[str]) -> bool:
        """Check if a value matches expected JSON schema type without coercion."""
        if isinstance(expected_type, list):
            return any(JSONCorrector.matches_type(val, t) for t in expected_type)
        if expected_type == "integer":
            return isinstance(val, int) and not isinstance(val, bool)
        if expected_type in ("number", "float"):
            return isinstance(val, (int, float)) and not isinstance(val, bool)
        if expected_type == "string":
            return isinstance(val, str)
        if expected_type == "boolean":
            return isinstance(val, bool)
        if expected_type == "array":
            return isinstance(val, list)
        if expected_type == "object":
            return isinstance(val, dict)
        if expected_type == "null":
            return val is None
        return False

    # -------------------------------------------------------------------------
    # Backward Compatibility Plan Builder
    # -------------------------------------------------------------------------

    def build_plan(
        self,
        target_data: Any,
        schema: Dict[str, Any] | None = None,
        reference_data: Any | None = None,
        file_path: str = "",
        profile_data: Dict[str, Any] | None = None,
        matching_key: str = "tagName",
    ) -> CorrectionPlan:
        """Construct a correction plan supporting both rule-based and reference-based modes."""
        if reference_data is not None:
            return self.build_reference_based_plan(
                target_data=target_data,
                reference_data=reference_data,
                matching_key=matching_key,
                file_path=file_path,
            )

        return self.build_rule_based_plan(
            target_data=target_data,
            profile_data=profile_data or schema or {},
            file_path=file_path,
        )

    # -------------------------------------------------------------------------
    # Mode 1: Rule-Based Correction
    # -------------------------------------------------------------------------

    def build_rule_based_plan(
        self,
        target_data: Any,
        profile_data: Dict[str, Any] | None = None,
        file_path: str = "",
        options: Dict[str, bool] | None = None,
    ) -> CorrectionPlan:
        """Identify safe corrections using configured validation rules and trusted defaults.

        Options:
            - coerce_numeric_strings (bool, default True)
            - coerce_unambiguous_types (bool, default True)
            - restore_trusted_defaults (bool, default True)
            - trim_whitespace (bool, default True)
            - normalize_formatting (bool, default True)
        """
        opts = {
            "coerce_numeric_strings": True,
            "coerce_unambiguous_types": True,
            "restore_trusted_defaults": True,
            "trim_whitespace": True,
            "normalize_formatting": False,
        }
        if options:
            opts.update(options)

        plan = CorrectionPlan(file_path=file_path, mode="RULE_BASED")

        if not isinstance(target_data, (dict, list)):
            plan.unresolved_issues.append("Target data must be a JSON object or array to analyze.")
            return plan

        profile = profile_data or {}
        structure = profile.get("structure", {})
        rules = profile.get("rules", {})
        trusted_defaults = rules.get("trusted_defaults", {})

        top_spec = structure.get("top_level", {})
        param_spec = structure.get("parameters_array", {})
        top_defaults = top_spec.get("defaults", {})
        param_defaults = param_spec.get("defaults", {})

        # Merge defaults into a lookup helper
        def get_trusted_default(field_name: str, scope: str = "parameter") -> Any:
            if scope == "top":
                if field_name in top_defaults:
                    return copy.deepcopy(top_defaults[field_name])
            elif scope == "parameter":
                if field_name in param_defaults:
                    return copy.deepcopy(param_defaults[field_name])
            if field_name in trusted_defaults:
                return copy.deepcopy(trusted_defaults[field_name])
            return None

        # 1. Top-Level Analysis (if target is dict)
        if isinstance(target_data, dict):
            # A. Check missing required/recommended top fields
            req_top = top_spec.get("required", [])
            rec_top = top_spec.get("recommended", [])
            for req_field in req_top + rec_top:
                if req_field not in target_data:
                    def_val = get_trusted_default(req_field, scope="top")
                    if def_val is not None:
                        if opts["restore_trusted_defaults"]:
                            plan.items.append(
                                CorrectionItem(
                                    path=f"$.{req_field}",
                                    action="RESTORE_DEFAULT_FIELD",
                                    original_value=None,
                                    corrected_value=def_val,
                                    reason=f"Restore missing top-level field '{req_field}' using trusted default",
                                    is_safe=True,
                                    selected=True,
                                    category="RULE_BASED",
                                    field_name=req_field,
                                )
                            )
                    elif req_field in req_top:
                        plan.unresolved_issues.append(
                            f"Missing required top-level field '{req_field}' has no configured trusted default; manual entry required"
                        )

            # B. Check top-level field types
            top_field_types = top_spec.get("field_types", {})
            for field_name, exp_t in top_field_types.items():
                if field_name in target_data:
                    curr_val = target_data[field_name]
                    if curr_val is not None and not self.matches_type(curr_val, exp_t):
                        if opts["coerce_unambiguous_types"] or opts["coerce_numeric_strings"]:
                            coerced, ok = self.coerce_type(curr_val, exp_t)
                            if ok:
                                plan.items.append(
                                    CorrectionItem(
                                        path=f"$.{field_name}",
                                        action="COERCE_TYPE",
                                        original_value=curr_val,
                                        corrected_value=coerced,
                                        reason=f"Convert unambiguous value from {type(curr_val).__name__} to expected {exp_t}",
                                        is_safe=True,
                                        selected=True,
                                        category="RULE_BASED",
                                        field_name=field_name,
                                    )
                                )
                            else:
                                plan.unresolved_issues.append(
                                    f"Field '$.{field_name}' with value '{curr_val}' ({type(curr_val).__name__}) cannot be safely coerced to {exp_t}; ambiguous value"
                                )

        # 2. Parameters Array Analysis
        param_field_name = param_spec.get("field_name", "parameters")
        param_list = None
        if isinstance(target_data, dict) and param_field_name in target_data:
            if isinstance(target_data[param_field_name], list):
                param_list = target_data[param_field_name]
        elif isinstance(target_data, list):
            param_list = target_data
            param_field_name = "$"

        if param_list is not None:
            tag_name_key = rules.get("tag_name_field", "tagName")
            param_req = param_spec.get("required_fields", [])
            param_rec = param_spec.get("recommended_fields", [])
            param_types = param_spec.get("field_types", {})
            disallow_null = param_spec.get("disallow_null", [])

            for idx, item in enumerate(param_list):
                if not isinstance(item, dict):
                    plan.unresolved_issues.append(
                        f"Item at index {idx} in {param_field_name} is not a valid JSON object; manual repair required"
                    )
                    continue

                tag_id = item.get(tag_name_key) or item.get("id") or f"Item[{idx}]"
                prefix_path = (
                    f"$.{param_field_name}[{tag_name_key}={tag_id}]"
                    if param_field_name != "$"
                    else f"$[{tag_name_key}={tag_id}]"
                )

                # A. Check missing required/recommended parameter fields
                for f_name in param_req + param_rec:
                    if f_name not in item:
                        def_val = get_trusted_default(f_name, scope="parameter")
                        if def_val is not None:
                            if opts["restore_trusted_defaults"]:
                                plan.items.append(
                                    CorrectionItem(
                                        path=f"{prefix_path}.{f_name}",
                                        action="RESTORE_DEFAULT_FIELD",
                                        original_value=None,
                                        corrected_value=def_val,
                                        reason=f"Restore missing field '{f_name}' in '{tag_id}' using trusted default",
                                        is_safe=True,
                                        selected=True,
                                        category="RULE_BASED",
                                        tag_name=str(tag_id),
                                        field_name=f_name,
                                    )
                                )
                        elif f_name in param_req:
                            plan.unresolved_issues.append(
                                f"Missing required parameter field '{f_name}' in '{tag_id}' has no configured trusted default; manual entry required"
                            )

                # B. Check null disallowed
                for null_f in disallow_null:
                    if null_f in item and item[null_f] is None:
                        def_val = get_trusted_default(null_f, scope="parameter")
                        if def_val is not None and opts["restore_trusted_defaults"]:
                            plan.items.append(
                                CorrectionItem(
                                    path=f"{prefix_path}.{null_f}",
                                    action="RESTORE_DEFAULT_FIELD",
                                    original_value=None,
                                    corrected_value=def_val,
                                    reason=f"Replace invalid null for '{null_f}' in '{tag_id}' with trusted default",
                                    is_safe=True,
                                    selected=True,
                                    category="RULE_BASED",
                                    tag_name=str(tag_id),
                                    field_name=null_f,
                                )
                            )
                        else:
                            plan.unresolved_issues.append(
                                f"Field '{null_f}' in '{tag_id}' is null where null is disallowed, and no trusted default is defined"
                            )

                # C. Check field types and numeric string conversions
                for f_name, exp_t in param_types.items():
                    if f_name in item and item[f_name] is not None:
                        val = item[f_name]
                        if not self.matches_type(val, exp_t):
                            if opts["coerce_unambiguous_types"] or opts["coerce_numeric_strings"]:
                                coerced, ok = self.coerce_type(val, exp_t)
                                if ok:
                                    plan.items.append(
                                        CorrectionItem(
                                            path=f"{prefix_path}.{f_name}",
                                            action="COERCE_TYPE",
                                            original_value=val,
                                            corrected_value=coerced,
                                            reason=f"Convert '{f_name}' in '{tag_id}' from {type(val).__name__} to expected {exp_t}",
                                            is_safe=True,
                                            selected=True,
                                            category="RULE_BASED",
                                            tag_name=str(tag_id),
                                            field_name=f_name,
                                        )
                                    )
                                else:
                                    plan.unresolved_issues.append(
                                        f"Field '{f_name}' in '{tag_id}' has value '{val}' ({type(val).__name__}) which cannot be safely converted to {exp_t}; ambiguous conversion"
                                    )

        # 3. Safe String Trimming Check
        if opts["trim_whitespace"]:
            self._find_whitespace_trims(target_data, "$", plan.items)

        # 4. Normalize JSON Formatting
        if opts["normalize_formatting"]:
            plan.items.append(
                CorrectionItem(
                    path="$",
                    action="NORMALIZE_FORMAT",
                    original_value="Unformatted JSON",
                    corrected_value="Standard 2-space indented JSON",
                    reason="Normalize JSON formatting, indentation, and structure",
                    is_safe=True,
                    selected=True,
                    category="RULE_BASED",
                    field_name="root",
                )
            )

        return plan

    # -------------------------------------------------------------------------
    # Mode 2: Reference-Based Correction
    # -------------------------------------------------------------------------

    def build_reference_based_plan(
        self,
        target_data: Any,
        reference_data: Any,
        matching_key: str = "tagName",
        file_path: str = "",
        ref_path: str = "",
        options: Dict[str, bool] | None = None,
    ) -> CorrectionPlan:
        """Compare target against trusted reference and construct selectable restoration items.

        Supported restorations:
            - Restoring missing fields
            - Restoring modified values
            - Recovering deleted parameter objects
            - Removing unwanted fields (default selected=False unless opted in)
            - Correcting data types using reference values
            - Preserving all unrelated values
            - Flagging ambiguous duplicate matching keys without guessing
        """
        opts = {
            "restore_missing_fields": True,
            "restore_modified_values": True,
            "recover_deleted_objects": True,
            "remove_unwanted_fields": False,  # Default off per safety requirements
            "correct_data_types": True,
        }
        if options:
            opts.update(options)

        plan = CorrectionPlan(
            file_path=file_path,
            reference_path=ref_path,
            mode="REFERENCE_BASED",
        )

        if not isinstance(target_data, dict) or not isinstance(reference_data, dict):
            plan.unresolved_issues.append("Both target and reference must be JSON objects for comparison.")
            return plan

        # 1. Compare Top-Level Fields
        all_top_keys = sorted(set(reference_data.keys()) | set(target_data.keys()))
        for k in all_top_keys:
            # Skip parameters list for dedicated key-aligned matching
            if isinstance(reference_data.get(k), list) and isinstance(target_data.get(k), list):
                continue

            ref_val = reference_data.get(k)
            tgt_val = target_data.get(k)

            # Missing in Target
            if k in reference_data and k not in target_data:
                plan.items.append(
                    CorrectionItem(
                        path=f"$.{k}",
                        action="RESTORE_FIELD",
                        original_value=None,
                        corrected_value=copy.deepcopy(ref_val),
                        reason=f"Restore missing top-level field '{k}' from reference",
                        is_safe=True,
                        selected=opts["restore_missing_fields"],
                        category="REFERENCE_BASED",
                        field_name=k,
                    )
                )
                continue

            # Unwanted in Target (Present in Target, Absent in Ref)
            if k in target_data and k not in reference_data:
                plan.items.append(
                    CorrectionItem(
                        path=f"$.{k}",
                        action="REMOVE_UNWANTED_FIELD",
                        original_value=tgt_val,
                        corrected_value=None,
                        reason=f"Remove unwanted top-level field '{k}' not found in reference",
                        is_safe=True,
                        selected=opts["remove_unwanted_fields"],
                        category="REFERENCE_BASED",
                        field_name=k,
                    )
                )
                continue

            # Present in Both
            if ref_val != tgt_val:
                # Type Mismatch
                if type(ref_val) is not type(tgt_val):
                    plan.items.append(
                        CorrectionItem(
                            path=f"$.{k}",
                            action="CORRECT_DATA_TYPE",
                            original_value=tgt_val,
                            corrected_value=copy.deepcopy(ref_val),
                            reason=f"Correct top-level field '{k}' type from {type(tgt_val).__name__} to {type(ref_val).__name__} matching reference",
                            is_safe=True,
                            selected=opts["correct_data_types"],
                            category="REFERENCE_BASED",
                            field_name=k,
                        )
                    )
                else:
                    # Value Mismatch
                    plan.items.append(
                        CorrectionItem(
                            path=f"$.{k}",
                            action="RESTORE_VALUE",
                            original_value=tgt_val,
                            corrected_value=copy.deepcopy(ref_val),
                            reason=f"Restore original value for '{k}' from reference ({tgt_val} -> {ref_val})",
                            is_safe=True,
                            selected=opts["restore_modified_values"],
                            category="REFERENCE_BASED",
                            field_name=k,
                        )
                    )

        # 2. Compare List / Parameter Objects Using Key-Aligned Matching
        # Locate candidate lists (e.g. "parameters" or any list of dicts)
        list_keys = [
            k
            for k in reference_data.keys()
            if isinstance(reference_data[k], list) and isinstance(target_data.get(k), list)
        ]

        for list_name in list_keys:
            ref_list = reference_data[list_name]
            tgt_list = target_data[list_name]

            ref_dicts = [it for it in ref_list if isinstance(it, dict)]
            tgt_dicts = [it for it in tgt_list if isinstance(it, dict)]

            # Check for Ambiguous duplicate matching keys in Ref or Target
            ref_counts: Dict[Any, int] = collections.defaultdict(int)
            tgt_counts: Dict[Any, int] = collections.defaultdict(int)
            for it in ref_dicts:
                if matching_key in it and it[matching_key] is not None:
                    ref_counts[it[matching_key]] += 1
            for it in tgt_dicts:
                if matching_key in it and it[matching_key] is not None:
                    tgt_counts[it[matching_key]] += 1

            ambiguous_keys = {k for k, c in ref_counts.items() if c > 1} | {
                k for k, c in tgt_counts.items() if c > 1
            }

            for amb_key in sorted(ambiguous_keys, key=str):
                plan.unresolved_issues.append(
                    f"Ambiguous matching key '{matching_key}={amb_key}' detected ({ref_counts[amb_key]} in Reference, {tgt_counts[amb_key]} in Target). Safe 1-to-1 restoration cannot be performed without manual review."
                )

            # Map unambiguous objects
            unambiguous_ref_map: Dict[Any, Dict[str, Any]] = {
                it[matching_key]: it
                for it in ref_dicts
                if matching_key in it and it[matching_key] is not None and it[matching_key] not in ambiguous_keys
            }
            unambiguous_tgt_map: Dict[Any, Dict[str, Any]] = {
                it[matching_key]: it
                for it in tgt_dicts
                if matching_key in it and it[matching_key] is not None and it[matching_key] not in ambiguous_keys
            }

            ref_keys = set(unambiguous_ref_map.keys())
            tgt_keys = set(unambiguous_tgt_map.keys())

            # A. Recover Deleted Parameter Objects (Present in Ref, Missing in Target)
            for k in sorted(ref_keys - tgt_keys, key=str):
                ref_obj = unambiguous_ref_map[k]
                plan.items.append(
                    CorrectionItem(
                        path=f"$.{list_name}[{matching_key}={k}]",
                        action="RECOVER_OBJECT",
                        original_value=None,
                        corrected_value=copy.deepcopy(ref_obj),
                        reason=f"Recover deleted parameter object '{k}' from reference",
                        is_safe=True,
                        selected=opts["recover_deleted_objects"],
                        category="REFERENCE_BASED",
                        tag_name=str(k),
                        field_name=matching_key,
                    )
                )

            # B. Remove Unwanted Parameter Objects (Present in Target, Missing in Ref)
            for k in sorted(tgt_keys - ref_keys, key=str):
                tgt_obj = unambiguous_tgt_map[k]
                plan.items.append(
                    CorrectionItem(
                        path=f"$.{list_name}[{matching_key}={k}]",
                        action="REMOVE_UNWANTED_OBJECT",
                        original_value=copy.deepcopy(tgt_obj),
                        corrected_value=None,
                        reason=f"Remove unwanted parameter object '{k}' not found in reference",
                        is_safe=True,
                        selected=opts["remove_unwanted_fields"],  # User must explicitly select!
                        category="REFERENCE_BASED",
                        tag_name=str(k),
                        field_name=matching_key,
                    )
                )

            # C. Matching Parameter Objects: Detailed Field-by-Field Restorations
            for k in sorted(ref_keys & tgt_keys, key=str):
                ref_obj = unambiguous_ref_map[k]
                tgt_obj = unambiguous_tgt_map[k]
                all_fields = sorted(set(ref_obj.keys()) | set(tgt_obj.keys()))

                for f in all_fields:
                    param_path = f"$.{list_name}[{matching_key}={k}].{f}"

                    # Missing field in Target parameter object
                    if f in ref_obj and f not in tgt_obj:
                        plan.items.append(
                            CorrectionItem(
                                path=param_path,
                                action="RESTORE_FIELD",
                                original_value=None,
                                corrected_value=copy.deepcopy(ref_obj[f]),
                                reason=f"Restore missing field '{f}' in parameter '{k}' from reference",
                                is_safe=True,
                                selected=opts["restore_missing_fields"],
                                category="REFERENCE_BASED",
                                tag_name=str(k),
                                field_name=f,
                            )
                        )
                        continue

                    # Unwanted field in Target parameter object
                    if f in tgt_obj and f not in ref_obj:
                        plan.items.append(
                            CorrectionItem(
                                path=param_path,
                                action="REMOVE_UNWANTED_FIELD",
                                original_value=tgt_obj[f],
                                corrected_value=None,
                                reason=f"Remove unwanted field '{f}' from parameter '{k}' not found in reference",
                                is_safe=True,
                                selected=opts["remove_unwanted_fields"],
                                category="REFERENCE_BASED",
                                tag_name=str(k),
                                field_name=f,
                            )
                        )
                        continue

                    # Field in Both
                    if ref_obj[f] != tgt_obj[f]:
                        # Type mismatch
                        if type(ref_obj[f]) is not type(tgt_obj[f]):
                            plan.items.append(
                                CorrectionItem(
                                    path=param_path,
                                    action="CORRECT_DATA_TYPE",
                                    original_value=tgt_obj[f],
                                    corrected_value=copy.deepcopy(ref_obj[f]),
                                    reason=f"Correct data type for '{f}' in '{k}' from {type(tgt_obj[f]).__name__} to {type(ref_obj[f]).__name__} matching reference",
                                    is_safe=True,
                                    selected=opts["correct_data_types"],
                                    category="REFERENCE_BASED",
                                    tag_name=str(k),
                                    field_name=f,
                                )
                            )
                        else:
                            # Value modified
                            plan.items.append(
                                CorrectionItem(
                                    path=param_path,
                                    action="RESTORE_VALUE",
                                    original_value=tgt_obj[f],
                                    corrected_value=copy.deepcopy(ref_obj[f]),
                                    reason=f"Restore modified value for '{f}' in '{k}' from reference ({tgt_obj[f]} -> {ref_obj[f]})",
                                    is_safe=True,
                                    selected=opts["restore_modified_values"],
                                    category="REFERENCE_BASED",
                                    tag_name=str(k),
                                    field_name=f,
                                )
                            )

        return plan

    # -------------------------------------------------------------------------
    # Plan Execution and Safe Writing
    # -------------------------------------------------------------------------

    def apply_plan(
        self,
        original_data: Any,
        plan: CorrectionPlan,
        save_path: str | Path | None = None,
        overwrite: bool = False,
        encoding: str = "utf-8",
    ) -> Tuple[Any, str, CorrectionReport, Optional[str]]:
        """Apply approved corrections in-memory and safely save to disk if requested.

        Guarantees:
            1. Never overwrites the original file automatically unless overwrite=True.
            2. Preserves all unrelated values.
            3. Preserves original data types exactly.
            4. Creates a timestamped backup (.bak) when overwriting.
            5. Preserves specified file encoding.

        Returns:
            (corrected_data, json_string, report, error_message)
        """
        corrected_data = copy.deepcopy(original_data)
        applied_items: List[CorrectionItem] = []
        rejected_items: List[CorrectionItem] = []

        for item in plan.items:
            if not item.selected:
                rejected_items.append(item)
                item.applied = False
                continue

            try:
                self._apply_single_correction(corrected_data, item)
                item.applied = True
                applied_items.append(item)
            except Exception as err:
                logger.error("Failed to apply correction at %s: %s", item.path, err)
                item.applied = False
                plan.unresolved_issues.append(f"Failed to apply correction at '{item.path}': {err}")
                rejected_items.append(item)

        try:
            formatted_json = json.dumps(corrected_data, indent=2, ensure_ascii=False) + "\n"
        except Exception as err:
            report = CorrectionReport(
                target_file=plan.file_path,
                reference_file=plan.reference_path or None,
                mode=plan.mode,
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                total_proposed=len(plan.items),
                total_applied=len(applied_items),
                total_rejected=len(rejected_items),
                applied_corrections=applied_items,
                rejected_corrections=rejected_items,
                unresolved_issues=plan.unresolved_issues,
            )
            return None, "", report, f"Failed to format corrected JSON: {err}"

        backup_file_path: Optional[str] = None
        output_file_path: Optional[str] = None

        if save_path:
            save_p = Path(save_path)
            target_p = Path(plan.file_path) if plan.file_path else None
            is_overwriting = target_p is not None and save_p.resolve() == target_p.resolve()

            if is_overwriting and not overwrite:
                report = CorrectionReport(
                    target_file=plan.file_path,
                    reference_file=plan.reference_path or None,
                    mode=plan.mode,
                    timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    total_proposed=len(plan.items),
                    total_applied=len(applied_items),
                    total_rejected=len(rejected_items),
                    applied_corrections=applied_items,
                    rejected_corrections=rejected_items,
                    unresolved_issues=plan.unresolved_issues,
                )
                return (
                    corrected_data,
                    formatted_json,
                    report,
                    "Safety check blocked automatic overwrite: overwrite must be explicitly confirmed.",
                )

            # Atomic write with backup if overwriting
            make_backup = is_overwriting
            success, bak_path, err = write_text_atomic_ext(
                save_p,
                formatted_json,
                make_backup=make_backup,
                encoding=encoding,
            )
            if not success:
                report = CorrectionReport(
                    target_file=plan.file_path,
                    reference_file=plan.reference_path or None,
                    mode=plan.mode,
                    timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    total_proposed=len(plan.items),
                    total_applied=len(applied_items),
                    total_rejected=len(rejected_items),
                    applied_corrections=applied_items,
                    rejected_corrections=rejected_items,
                    unresolved_issues=plan.unresolved_issues,
                )
                return corrected_data, formatted_json, report, f"Failed to save corrected file: {err}"

            output_file_path = str(save_p.resolve())
            if bak_path:
                backup_file_path = str(bak_path.resolve())

        report = CorrectionReport(
            target_file=plan.file_path,
            reference_file=plan.reference_path or None,
            mode=plan.mode,
            timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            total_proposed=len(plan.items),
            total_applied=len(applied_items),
            total_rejected=len(rejected_items),
            applied_corrections=applied_items,
            rejected_corrections=rejected_items,
            unresolved_issues=plan.unresolved_issues,
            backup_file=backup_file_path,
            output_file=output_file_path,
            encoding_used=encoding,
        )

        return corrected_data, formatted_json, report, None

    def _apply_single_correction(self, root: Any, item: CorrectionItem) -> None:
        """Apply a single path-based correction to the in-memory JSON data tree."""
        path = item.path.strip()

        # Root formatting action
        if path == "$":
            return

        # 1. Parameter list matching-key path: $.parameters[key=val].field or $.parameters[key=val]
        match = re.match(r"^\$\.([a-zA-Z0-9_-]+)\[([a-zA-Z0-9_-]+)=([^\]]+)\](?:\.([a-zA-Z0-9_.-]+))?$", path)
        if match:
            list_name, key_name, key_val, sub_field = match.groups()
            if isinstance(root, dict) and list_name in root and isinstance(root[list_name], list):
                param_list = root[list_name]

                # Match target dict
                target_obj = None
                target_idx = -1
                for idx, elem in enumerate(param_list):
                    if isinstance(elem, dict) and str(elem.get(key_name)) == str(key_val):
                        target_obj = elem
                        target_idx = idx
                        break

                if sub_field:
                    # Operating on a field within the matching object
                    if target_obj is not None:
                        if item.action == "REMOVE_UNWANTED_FIELD":
                            target_obj.pop(sub_field, None)
                        else:
                            target_obj[sub_field] = copy.deepcopy(item.corrected_value)
                    return
                else:
                    # Operating on the entire object
                    if item.action == "RECOVER_OBJECT":
                        if target_obj is None:
                            param_list.append(copy.deepcopy(item.corrected_value))
                    elif item.action == "REMOVE_UNWANTED_OBJECT":
                        if target_idx != -1:
                            param_list.pop(target_idx)
                    return

        # 2. General path navigation: e.g. $.field or $.parameters[0].field
        clean_path = path.lstrip("$.").strip()
        tokens = re.findall(r"[^.\[\]]+", clean_path)

        if not tokens:
            return

        current = root
        for token in tokens[:-1]:
            if isinstance(current, list) and token.isdigit():
                current = current[int(token)]
            elif isinstance(current, dict):
                if token not in current:
                    current[token] = {}
                current = current[token]
            else:
                return

        last_token = tokens[-1]
        if item.action in ("REMOVE_UNWANTED_FIELD", "REMOVE_UNWANTED_OBJECT"):
            if isinstance(current, dict):
                current.pop(last_token, None)
            elif isinstance(current, list) and last_token.isdigit():
                idx = int(last_token)
                if 0 <= idx < len(current):
                    current.pop(idx)
        else:
            if isinstance(current, dict):
                current[last_token] = copy.deepcopy(item.corrected_value)
            elif isinstance(current, list) and last_token.isdigit():
                current[int(last_token)] = copy.deepcopy(item.corrected_value)

    # -------------------------------------------------------------------------
    # Helper Inspection Methods
    # -------------------------------------------------------------------------

    def _find_whitespace_trims(self, node: Any, path: str, items: List[CorrectionItem]) -> None:
        """Recursively scan for string values with unnecessary leading/trailing whitespace."""
        if isinstance(node, dict):
            for k, v in node.items():
                sub_path = f"{path}.{k}"
                if isinstance(v, str) and (v != v.strip()):
                    items.append(
                        CorrectionItem(
                            path=sub_path,
                            action="TRIM_WHITESPACE",
                            original_value=v,
                            corrected_value=v.strip(),
                            reason=f"Trim unnecessary whitespace from '{v}'",
                            is_safe=True,
                            selected=True,
                            category="RULE_BASED",
                            field_name=k,
                        )
                    )
                else:
                    self._find_whitespace_trims(v, sub_path, items)
        elif isinstance(node, list):
            for i, elem in enumerate(node):
                sub_path = f"{path}[{i}]"
                if isinstance(elem, str) and (elem != elem.strip()):
                    items.append(
                        CorrectionItem(
                            path=sub_path,
                            action="TRIM_WHITESPACE",
                            original_value=elem,
                            corrected_value=elem.strip(),
                            reason=f"Trim unnecessary whitespace from '{elem}'",
                            is_safe=True,
                            selected=True,
                            category="RULE_BASED",
                        )
                    )
                else:
                    self._find_whitespace_trims(elem, sub_path, items)
