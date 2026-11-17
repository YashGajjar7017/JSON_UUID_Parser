"""Session Tracker for monitoring processed files, operations, and KPI metrics."""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class OperationRecord:
    """Record of a single file operation in JSON Config Doctor."""

    timestamp: str
    operation: str  # "Validation", "Comparison", "Correction", "Rule Edit"
    target_file: str
    status: str     # "SUCCESS", "PASSED", "FAILED", "WARNING", "MODIFIED", "RESTORED"
    summary: str
    details: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "operation": self.operation,
            "target_file": self.target_file,
            "status": self.status,
            "summary": self.summary,
            "details": self.details,
        }


class SessionTracker:
    """Singleton session tracking engine managing runtime metrics and history."""

    _instance: Optional[SessionTracker] = None

    def __init__(self) -> None:
        self.total_processed: int = 0
        self.successful_validations: int = 0
        self.files_with_errors: int = 0
        self.corrections_applied: int = 0
        self.recent_operations: List[OperationRecord] = []
        self._max_records: int = 50

    @classmethod
    def get_instance(cls) -> SessionTracker:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def record_validation(self, file_path: str, is_valid: bool, error_count: int, warning_count: int) -> None:
        """Record the outcome of a validation run."""
        self.total_processed += 1
        if is_valid and error_count == 0:
            self.successful_validations += 1
            status = "PASSED"
            summary = "File passed all schema and rule checks"
        else:
            self.files_with_errors += 1
            status = "FAILED"
            summary = f"{error_count} error(s), {warning_count} warning(s) detected"

        self._add_operation(
            OperationRecord(
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                operation="Validation",
                target_file=file_path,
                status=status,
                summary=summary,
                details=f"Errors: {error_count}, Warnings: {warning_count}",
            )
        )

    def record_comparison(self, target_file: str, ref_file: str, changes_count: int, diff_summary: str) -> None:
        """Record the outcome of a comparison run."""
        self.total_processed += 1
        status = "MODIFIED" if changes_count > 0 else "IDENTICAL"
        self._add_operation(
            OperationRecord(
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                operation="Comparison",
                target_file=target_file,
                status=status,
                summary=f"Compared against {ref_file}: {changes_count} differences",
                details=diff_summary,
            )
        )

    def record_correction(self, file_path: str, applied_count: int, mode: str, backup_path: Optional[str] = None) -> None:
        """Record the outcome of an automated correction run."""
        self.total_processed += 1
        self.corrections_applied += applied_count
        status = "RESTORED" if applied_count > 0 else "SKIPPED"
        details = f"Mode: {mode}, Applied: {applied_count}"
        if backup_path:
            details += f", Backup: {backup_path}"

        self._add_operation(
            OperationRecord(
                timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                operation="Correction",
                target_file=file_path,
                status=status,
                summary=f"{applied_count} correction(s) applied ({mode})",
                details=details,
            )
        )

    def _add_operation(self, record: OperationRecord) -> None:
        self.recent_operations.insert(0, record)
        if len(self.recent_operations) > self._max_records:
            self.recent_operations.pop()
        logger.debug("Session operation recorded: %s on %s -> %s", record.operation, record.target_file, record.status)

    def clear_history(self) -> None:
        """Clear the operation history and reset metrics."""
        self.recent_operations.clear()
        self.total_processed = 0
        self.successful_validations = 0
        self.files_with_errors = 0
        self.corrections_applied = 0

