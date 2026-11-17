"""JSON Comparator engine with key-aligned matching and ambiguity detection.

Supports comparing solar telemetry configurations and UUID-based configurations
with granular field-level diffing and difference classification.
"""

from __future__ import annotations

import collections
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from src.core.models import ComparisonResult, DiffItem, DiffType
from src.core.parser import JSONLoader
from src.utils.logger import get_logger

logger = get_logger(__name__)


class JSONComparator:
    """Compares two JSON configuration files with structural and value diffing."""

    DEFAULT_MATCHING_KEY = "tagName"

    def __init__(self, default_matching_key: str = "tagName") -> None:
        self.default_matching_key = default_matching_key

    def compare_files(
        self,
        ref_path: str | Path,
        target_path: str | Path,
        matching_key: str | None = None,
        include_unchanged: bool = True,
    ) -> ComparisonResult:
        """Load two JSON files from disk and execute comparison without modifying either file."""
        active_key = matching_key or self.default_matching_key

        ref_data, _, ref_err = JSONLoader.load_file(ref_path)
        if ref_err:
            return ComparisonResult(
                ref_path=str(ref_path),
                target_path=str(target_path),
                matching_key=active_key,
                diffs=[
                    DiffItem(
                        tag_name="-",
                        field="$",
                        ref_value=None,
                        target_value=None,
                        diff_type=DiffType.INVALID,
                        details=f"Reference file syntax/parse error: {ref_err.message}",
                    )
                ],
            )

        target_data, _, target_err = JSONLoader.load_file(target_path)
        if target_err:
            return ComparisonResult(
                ref_path=str(ref_path),
                target_path=str(target_path),
                matching_key=active_key,
                diffs=[
                    DiffItem(
                        tag_name="-",
                        field="$",
                        ref_value=None,
                        target_value=None,
                        diff_type=DiffType.INVALID,
                        details=f"Target file syntax/parse error: {target_err.message}",
                    )
                ],
            )

        return self.compare_data(
            ref_data=ref_data,
            target_data=target_data,
            ref_path=str(ref_path),
            target_path=str(target_path),
            matching_key=active_key,
            include_unchanged=include_unchanged,
        )

    def compare_data(
        self,
        ref_data: Any,
        target_data: Any,
        ref_path: str = "Reference",
        target_path: str = "Target",
        matching_key: str | None = None,
        include_unchanged: bool = True,
    ) -> ComparisonResult:
        """Perform comprehensive diff between Reference and Target data structures."""
        active_key = matching_key or self.default_matching_key
        diffs: List[DiffItem] = []

        # Compare Root Structures
        if type(ref_data) is not type(target_data):
            diffs.append(
                DiffItem(
                    tag_name="-",
                    field="$",
                    ref_value=type(ref_data).__name__,
                    target_value=type(target_data).__name__,
                    diff_type=DiffType.INVALID,
                    details=f"Root structure type mismatch: {type(ref_data).__name__} vs {type(target_data).__name__}",
                )
            )
            return ComparisonResult(
                ref_path=ref_path,
                target_path=target_path,
                matching_key=active_key,
                diffs=diffs,
            )

        if isinstance(ref_data, dict):
            self._compare_dicts(
                ref_dict=ref_data,
                target_dict=target_data,
                prefix="$",
                matching_key=active_key,
                diffs=diffs,
                include_unchanged=include_unchanged,
            )
        elif isinstance(ref_data, list):
            self._compare_parameter_lists(
                ref_list=ref_data,
                target_list=target_data,
                list_name="root",
                matching_key=active_key,
                diffs=diffs,
                include_unchanged=include_unchanged,
            )
        else:
            # Root scalar comparison
            if ref_data == target_data:
                if include_unchanged:
                    diffs.append(
                        DiffItem(
                            tag_name="-",
                            field="$",
                            ref_value=ref_data,
                            target_value=target_data,
                            diff_type=DiffType.UNCHANGED,
                            details="Root values are identical",
                        )
                    )
            else:
                diffs.append(
                    DiffItem(
                        tag_name="-",
                        field="$",
                        ref_value=ref_data,
                        target_value=target_data,
                        diff_type=DiffType.MODIFIED,
                        details="Root values differ",
                    )
                )

        return ComparisonResult(
            ref_path=ref_path,
            target_path=target_path,
            matching_key=active_key,
            diffs=diffs,
        )

    def _compare_dicts(
        self,
        ref_dict: Dict[str, Any],
        target_dict: Dict[str, Any],
        prefix: str,
        matching_key: str,
        diffs: List[DiffItem],
        include_unchanged: bool,
    ) -> None:
        """Compare two dictionary objects across all keys."""
        all_keys = sorted(set(ref_dict.keys()) | set(target_dict.keys()))

        for k in all_keys:
            current_field = k if prefix == "$" else f"{prefix}.{k}"

            # Present in Ref, Missing in Target
            if k in ref_dict and k not in target_dict:
                ref_val = ref_dict[k]
                if isinstance(ref_val, list):
                    # Missing list of parameters
                    self._expand_missing_list(ref_val, current_field, matching_key, diffs)
                elif isinstance(ref_val, dict):
                    diffs.append(
                        DiffItem(
                            tag_name="-",
                            field=current_field,
                            ref_value=f"<Object with {len(ref_val)} keys>",
                            target_value=None,
                            diff_type=DiffType.MISSING,
                            details="Entire object missing in Target",
                        )
                    )
                else:
                    diffs.append(
                        DiffItem(
                            tag_name="-",
                            field=current_field,
                            ref_value=ref_val,
                            target_value=None,
                            diff_type=DiffType.MISSING,
                            details="Top-level parameter missing in Target",
                        )
                    )
                continue

            # Present in Target, Added relative to Ref
            if k in target_dict and k not in ref_dict:
                target_val = target_dict[k]
                if isinstance(target_val, list):
                    self._expand_added_list(target_val, current_field, matching_key, diffs)
                elif isinstance(target_val, dict):
                    diffs.append(
                        DiffItem(
                            tag_name="-",
                            field=current_field,
                            ref_value=None,
                            target_value=f"<Object with {len(target_val)} keys>",
                            diff_type=DiffType.ADDED,
                            details="Entire object added in Target",
                        )
                    )
                else:
                    diffs.append(
                        DiffItem(
                            tag_name="-",
                            field=current_field,
                            ref_value=None,
                            target_value=target_val,
                            diff_type=DiffType.ADDED,
                            details="New top-level parameter added in Target",
                        )
                    )
                continue

            # Present in Both
            ref_val = ref_dict[k]
            target_val = target_dict[k]

            # Both are lists (e.g. parameters, telemetry, registers)
            if isinstance(ref_val, list) and isinstance(target_val, list):
                self._compare_parameter_lists(
                    ref_list=ref_val,
                    target_list=target_val,
                    list_name=current_field,
                    matching_key=matching_key,
                    diffs=diffs,
                    include_unchanged=include_unchanged,
                )
            elif isinstance(ref_val, dict) and isinstance(target_val, dict):
                self._compare_dicts(
                    ref_dict=ref_val,
                    target_dict=target_val,
                    prefix=current_field,
                    matching_key=matching_key,
                    diffs=diffs,
                    include_unchanged=include_unchanged,
                )
            elif type(ref_val) is not type(target_val):
                diffs.append(
                    DiffItem(
                        tag_name="-",
                        field=current_field,
                        ref_value=f"{ref_val} ({type(ref_val).__name__})",
                        target_value=f"{target_val} ({type(target_val).__name__})",
                        diff_type=DiffType.INVALID,
                        details=f"Data type mismatch: {type(ref_val).__name__} vs {type(target_val).__name__}",
                    )
                )
            else:
                # Same scalar type
                if ref_val == target_val:
                    if include_unchanged:
                        diffs.append(
                            DiffItem(
                                tag_name="-",
                                field=current_field,
                                ref_value=ref_val,
                                target_value=target_val,
                                diff_type=DiffType.UNCHANGED,
                                details="Values are identical",
                            )
                        )
                else:
                    diffs.append(
                        DiffItem(
                            tag_name="-",
                            field=current_field,
                            ref_value=ref_val,
                            target_value=target_val,
                            diff_type=DiffType.MODIFIED,
                            details=f"Top-level value modified from {ref_val} to {target_val}",
                        )
                    )

    def _compare_parameter_lists(
        self,
        ref_list: List[Any],
        target_list: List[Any],
        list_name: str,
        matching_key: str,
        diffs: List[DiffItem],
        include_unchanged: bool,
    ) -> None:
        """Compare two parameter lists using key-aligned matching and ambiguity detection."""
        # 1. Inspect for non-object elements (INVALID)
        for idx, item in enumerate(ref_list):
            if not isinstance(item, dict):
                diffs.append(
                    DiffItem(
                        tag_name=f"Index #{idx}",
                        field=f"{list_name}[{idx}]",
                        ref_value=str(item),
                        target_value=None,
                        diff_type=DiffType.INVALID,
                        details=f"Reference list item at index {idx} is not a valid JSON object",
                    )
                )

        for idx, item in enumerate(target_list):
            if not isinstance(item, dict):
                diffs.append(
                    DiffItem(
                        tag_name=f"Index #{idx}",
                        field=f"{list_name}[{idx}]",
                        ref_value=None,
                        target_value=str(item),
                        diff_type=DiffType.INVALID,
                        details=f"Target list item at index {idx} is not a valid JSON object",
                    )
                )

        ref_dicts = [item for item in ref_list if isinstance(item, dict)]
        target_dicts = [item for item in target_list if isinstance(item, dict)]

        # 2. Count occurrences of matching_key to detect duplicate keys (AMBIGUOUS)
        ref_key_counts: Dict[Any, int] = collections.defaultdict(int)
        for item in ref_dicts:
            if matching_key in item and item[matching_key] is not None:
                ref_key_counts[item[matching_key]] += 1

        target_key_counts: Dict[Any, int] = collections.defaultdict(int)
        for item in target_dicts:
            if matching_key in item and item[matching_key] is not None:
                target_key_counts[item[matching_key]] += 1

        # Ambiguous keys are any keys appearing > 1 in reference OR target
        ambiguous_keys = {k for k, count in ref_key_counts.items() if count > 1} | {
            k for k, count in target_key_counts.items() if count > 1
        }

        for amb_key in sorted(ambiguous_keys, key=str):
            ref_matches = [it for it in ref_dicts if it.get(matching_key) == amb_key]
            target_matches = [it for it in target_dicts if it.get(matching_key) == amb_key]

            diffs.append(
                DiffItem(
                    tag_name=str(amb_key),
                    field=f"{list_name}[{matching_key}={amb_key}]",
                    ref_value=f"{len(ref_matches)} record(s) in Reference",
                    target_value=f"{len(target_matches)} record(s) in Target",
                    diff_type=DiffType.AMBIGUOUS,
                    details=(
                        f"Duplicate matching key '{matching_key}={amb_key}' detected "
                        f"({len(ref_matches)} in Reference, {len(target_matches)} in Target). "
                        "Ambiguous 1-to-1 mapping requires manual review."
                    ),
                )
            )

        # 3. Check for items missing the matching key entirely
        for idx, item in enumerate(ref_dicts):
            if matching_key not in item or item[matching_key] is None:
                diffs.append(
                    DiffItem(
                        tag_name=f"Ref #{idx}",
                        field=f"{list_name}[{idx}]",
                        ref_value=str(item),
                        target_value=None,
                        diff_type=DiffType.INVALID,
                        details=f"Reference object is missing matching key '{matching_key}'",
                    )
                )

        for idx, item in enumerate(target_dicts):
            if matching_key not in item or item[matching_key] is None:
                diffs.append(
                    DiffItem(
                        tag_name=f"Target #{idx}",
                        field=f"{list_name}[{idx}]",
                        ref_value=None,
                        target_value=str(item),
                        diff_type=DiffType.INVALID,
                        details=f"Target object is missing matching key '{matching_key}'",
                    )
                )

        # 4. Map unambiguous objects by matching key
        unambiguous_ref_map: Dict[Any, Dict[str, Any]] = {
            item[matching_key]: item
            for item in ref_dicts
            if matching_key in item and item[matching_key] is not None and item[matching_key] not in ambiguous_keys
        }

        unambiguous_target_map: Dict[Any, Dict[str, Any]] = {
            item[matching_key]: item
            for item in target_dicts
            if matching_key in item and item[matching_key] is not None and item[matching_key] not in ambiguous_keys
        }

        ref_keys = set(unambiguous_ref_map.keys())
        target_keys = set(unambiguous_target_map.keys())

        # 5. Missing Parameters (Present in Ref, Missing in Target)
        for k in sorted(ref_keys - target_keys, key=str):
            ref_item = unambiguous_ref_map[k]
            for f_name, f_val in ref_item.items():
                diffs.append(
                    DiffItem(
                        tag_name=str(k),
                        field=f"{list_name}.{f_name}",
                        ref_value=f_val,
                        target_value=None,
                        diff_type=DiffType.MISSING,
                        details=f"Parameter '{k}' is missing in Target configuration",
                    )
                )

        # 6. Added Parameters (Present in Target, Added relative to Ref)
        for k in sorted(target_keys - ref_keys, key=str):
            target_item = unambiguous_target_map[k]
            for f_name, f_val in target_item.items():
                diffs.append(
                    DiffItem(
                        tag_name=str(k),
                        field=f"{list_name}.{f_name}",
                        ref_value=None,
                        target_value=f_val,
                        diff_type=DiffType.ADDED,
                        details=f"Parameter '{k}' is newly added in Target configuration",
                    )
                )

        # 7. Matching Parameters: Compare all fields of matching parameter objects
        for k in sorted(ref_keys & target_keys, key=str):
            ref_item = unambiguous_ref_map[k]
            target_item = unambiguous_target_map[k]
            all_fields = sorted(set(ref_item.keys()) | set(target_item.keys()))

            for f_name in all_fields:
                field_path = f"{list_name}.{f_name}"

                # Field missing in target parameter
                if f_name in ref_item and f_name not in target_item:
                    diffs.append(
                        DiffItem(
                            tag_name=str(k),
                            field=field_path,
                            ref_value=ref_item[f_name],
                            target_value=None,
                            diff_type=DiffType.MISSING,
                            details=f"Field '{f_name}' is missing in Target parameter '{k}'",
                        )
                    )
                    continue

                # Field added in target parameter
                if f_name in target_item and f_name not in ref_item:
                    diffs.append(
                        DiffItem(
                            tag_name=str(k),
                            field=field_path,
                            ref_value=None,
                            target_value=target_item[f_name],
                            diff_type=DiffType.ADDED,
                            details=f"Field '{f_name}' is newly added in Target parameter '{k}'",
                        )
                    )
                    continue

                # Field present in both
                r_val = ref_item[f_name]
                t_val = target_item[f_name]

                if type(r_val) is not type(t_val) and not (
                    isinstance(r_val, (int, float)) and isinstance(t_val, (int, float))
                ):
                    diffs.append(
                        DiffItem(
                            tag_name=str(k),
                            field=field_path,
                            ref_value=f"{r_val} ({type(r_val).__name__})",
                            target_value=f"{t_val} ({type(t_val).__name__})",
                            diff_type=DiffType.INVALID,
                            details=f"Field '{f_name}' type mismatch in parameter '{k}': {type(r_val).__name__} vs {type(t_val).__name__}",
                        )
                    )
                elif r_val == t_val:
                    if include_unchanged:
                        diffs.append(
                            DiffItem(
                                tag_name=str(k),
                                field=field_path,
                                ref_value=r_val,
                                target_value=t_val,
                                diff_type=DiffType.UNCHANGED,
                                details="Field values match exactly",
                            )
                        )
                else:
                    diffs.append(
                        DiffItem(
                            tag_name=str(k),
                            field=field_path,
                            ref_value=r_val,
                            target_value=t_val,
                            diff_type=DiffType.MODIFIED,
                            details=f"Field '{f_name}' modified from {r_val} to {t_val}",
                        )
                    )

    def _expand_missing_list(
        self,
        ref_list: List[Any],
        list_name: str,
        matching_key: str,
        diffs: List[DiffItem],
    ) -> None:
        """Expand all fields of a missing list of parameter objects."""
        diffs.append(
            DiffItem(
                tag_name="-",
                field=list_name,
                ref_value=f"<List of {len(ref_list)} items>",
                target_value=None,
                diff_type=DiffType.MISSING,
                details=f"Array '{list_name}' is missing in Target",
            )
        )
        for idx, item in enumerate(ref_list):
            if isinstance(item, dict):
                tag = str(item.get(matching_key) or f"Param #{idx + 1}")
                for f_name, f_val in item.items():
                    diffs.append(
                        DiffItem(
                            tag_name=tag,
                            field=f"{list_name}.{f_name}",
                            ref_value=f_val,
                            target_value=None,
                            diff_type=DiffType.MISSING,
                            details=f"Parameter '{tag}' missing in Target",
                        )
                    )

    def _expand_added_list(
        self,
        target_list: List[Any],
        list_name: str,
        matching_key: str,
        diffs: List[DiffItem],
    ) -> None:
        """Expand all fields of an added list of parameter objects."""
        diffs.append(
            DiffItem(
                tag_name="-",
                field=list_name,
                ref_value=None,
                target_value=f"<List of {len(target_list)} items>",
                diff_type=DiffType.ADDED,
                details=f"Array '{list_name}' is newly added in Target",
            )
        )
        for idx, item in enumerate(target_list):
            if isinstance(item, dict):
                tag = str(item.get(matching_key) or f"Param #{idx + 1}")
                for f_name, f_val in item.items():
                    diffs.append(
                        DiffItem(
                            tag_name=tag,
                            field=f"{list_name}.{f_name}",
                            ref_value=None,
                            target_value=f_val,
                            diff_type=DiffType.ADDED,
                            details=f"Parameter '{tag}' added in Target",
                        )
                    )
