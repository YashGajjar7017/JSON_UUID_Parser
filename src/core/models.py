"""Core data models representing validation issues, diffs, and corrections."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class IssueSeverity(str, Enum):
    """Severity classification for validation findings."""

    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class ValidationIssue:
    """Represents a single validation irregularity or finding."""

    severity: IssueSeverity
    field: str
    tag_name: str = "-"
    expected: str = ""
    actual: str = ""
    description: str = ""
    suggestion: str = ""
    line: int = 1
    column: int = 1
    code: str = "GENERIC_ISSUE"

    # Backward compatibility properties
    @property
    def message(self) -> str:
        return self.description

    @property
    def path(self) -> str:
        return self.field

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity.value,
            "field": self.field,
            "tag_name": self.tag_name,
            "expected": self.expected,
            "actual": self.actual,
            "description": self.description,
            "suggestion": self.suggestion,
            "line": self.line,
            "column": self.column,
            "code": self.code,
        }


@dataclass
class ValidationResult:
    """Summary of a complete validation run on a JSON document."""

    is_valid: bool
    file_path: str = ""
    profile_name: str = "Standard"
    issues: List[ValidationIssue] = field(default_factory=list)
    total_checks: int = 0
    passed_checks: int = 0

    @property
    def error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == IssueSeverity.INFO)


class DiffType(str, Enum):
    """Classification of difference between two configurations."""

    UNCHANGED = "UNCHANGED"
    MODIFIED = "MODIFIED"
    MISSING = "MISSING"       # Present in Reference, absent in Target
    DELETED = "MISSING"       # Backward compatibility alias
    ADDED = "ADDED"           # Present in Target, absent in Reference
    INVALID = "INVALID"       # Malformed type, syntax error, or unparseable record
    AMBIGUOUS = "AMBIGUOUS"   # Duplicate matching key requiring manual review


@dataclass
class DiffItem:
    """Represents a single comparison difference entry."""

    tag_name: str = "-"
    field: str = "$"
    ref_value: Any = None
    target_value: Any = None
    diff_type: DiffType = DiffType.MODIFIED
    details: str = ""

    # Backward compatibility property
    @property
    def path(self) -> str:
        if self.field.startswith("$"):
            return self.field
        return f"$.{self.field}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tag_name": self.tag_name,
            "field": self.field,
            "ref_value": self.ref_value,
            "target_value": self.target_value,
            "diff_type": self.diff_type.value,
            "details": self.details,
        }


@dataclass
class ComparisonResult:
    """Result of a structural and value comparison between two files."""

    ref_path: str
    target_path: str
    matching_key: str = "tagName"
    diffs: List[DiffItem] = field(default_factory=list)

    @property
    def total_compared(self) -> int:
        return len(self.diffs)

    @property
    def unchanged_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type == DiffType.UNCHANGED)

    @property
    def modified_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type == DiffType.MODIFIED)

    @property
    def missing_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type in (DiffType.MISSING, DiffType.DELETED))

    @property
    def deleted_count(self) -> int:
        """Backward compatibility alias for missing_count."""
        return self.missing_count

    @property
    def added_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type == DiffType.ADDED)

    @property
    def invalid_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type == DiffType.INVALID)

    @property
    def ambiguous_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type == DiffType.AMBIGUOUS)

    @property
    def changes_count(self) -> int:
        return sum(1 for d in self.diffs if d.diff_type != DiffType.UNCHANGED)

    @property
    def type_mismatch_count(self) -> int:
        """Backward compatibility alias for invalid count."""
        return self.invalid_count


@dataclass
class CorrectionItem:
    """Represents a single safe correction proposed or applied."""

    path: str
    action: str  # e.g., "COERCE_TYPE", "RESTORE_DEFAULT_FIELD", "TRIM_WHITESPACE", "RESTORE_VALUE", "RESTORE_FIELD", "RECOVER_OBJECT", "REMOVE_UNWANTED_FIELD", "REMOVE_UNWANTED_OBJECT", "CORRECT_DATA_TYPE", "NORMALIZE_FORMAT"
    original_value: Any
    corrected_value: Any
    reason: str
    is_safe: bool = True
    applied: bool = False
    selected: bool = True
    category: str = "RULE_BASED"  # "RULE_BASED" or "REFERENCE_BASED"
    tag_name: str = "-"
    field_name: str = ""
    details: str = ""
    original_type: str = ""
    corrected_type: str = ""

    def __post_init__(self) -> None:
        if not self.original_type and self.original_value is not None:
            self.original_type = type(self.original_value).__name__
        elif self.original_value is None:
            self.original_type = "None"

        if not self.corrected_type and self.corrected_value is not None:
            self.corrected_type = type(self.corrected_value).__name__
        elif self.corrected_value is None:
            self.corrected_type = "None"

        if not self.field_name and self.path:
            # Derive field name from path if not explicitly provided
            if "." in self.path:
                self.field_name = self.path.split(".")[-1]
            elif "[" in self.path:
                self.field_name = self.path.split("[")[0].lstrip("$.")
            else:
                self.field_name = self.path.lstrip("$.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "action": self.action,
            "original_value": self.original_value,
            "corrected_value": self.corrected_value,
            "reason": self.reason,
            "is_safe": self.is_safe,
            "applied": self.applied,
            "selected": self.selected,
            "category": self.category,
            "tag_name": self.tag_name,
            "field_name": self.field_name,
            "details": self.details,
            "original_type": self.original_type,
            "corrected_type": self.corrected_type,
        }


@dataclass
class CorrectionPlan:
    """Collection of corrections ready to preview and safely apply."""

    file_path: str
    items: List[CorrectionItem] = field(default_factory=list)
    reference_path: str = ""
    mode: str = "RULE_BASED"  # "RULE_BASED", "REFERENCE_BASED", or "HYBRID"
    unresolved_issues: List[str] = field(default_factory=list)
    syntax_errors: List[str] = field(default_factory=list)
    encoding: str = "utf-8"

    @property
    def safe_items(self) -> List[CorrectionItem]:
        return [i for i in self.items if i.is_safe]

    @property
    def selected_items(self) -> List[CorrectionItem]:
        return [i for i in self.items if i.selected]

    @property
    def applied_items(self) -> List[CorrectionItem]:
        return [i for i in self.items if i.applied]

    @property
    def rejected_items(self) -> List[CorrectionItem]:
        return [i for i in self.items if not i.selected]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_path,
            "reference_path": self.reference_path,
            "mode": self.mode,
            "encoding": self.encoding,
            "total_items": len(self.items),
            "selected_items": len(self.selected_items),
            "safe_items": len(self.safe_items),
            "unresolved_issues": self.unresolved_issues,
            "syntax_errors": self.syntax_errors,
            "items": [item.to_dict() for item in self.items],
        }


@dataclass
class CorrectionReport:
    """Audit report for an applied correction operation."""

    target_file: str
    reference_file: Optional[str] = None
    mode: str = "RULE_BASED"
    timestamp: str = ""
    total_proposed: int = 0
    total_applied: int = 0
    total_rejected: int = 0
    applied_corrections: List[CorrectionItem] = field(default_factory=list)
    rejected_corrections: List[CorrectionItem] = field(default_factory=list)
    unresolved_issues: List[str] = field(default_factory=list)
    backup_file: Optional[str] = None
    output_file: Optional[str] = None
    encoding_used: str = "utf-8"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "target_file": self.target_file,
            "reference_file": self.reference_file,
            "mode": self.mode,
            "timestamp": self.timestamp,
            "total_proposed": self.total_proposed,
            "total_applied": self.total_applied,
            "total_rejected": self.total_rejected,
            "applied_corrections": [c.to_dict() for c in self.applied_corrections],
            "rejected_corrections": [c.to_dict() for c in self.rejected_corrections],
            "unresolved_issues": self.unresolved_issues,
            "backup_file": self.backup_file,
            "output_file": self.output_file,
            "encoding_used": self.encoding_used,
        }
