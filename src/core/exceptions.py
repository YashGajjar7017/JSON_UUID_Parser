"""Custom exception hierarchy for JSON Config Doctor."""

from __future__ import annotations


class JSONConfigDoctorError(Exception):
    """Base exception for all domain-specific errors."""

    def __init__(self, message: str, details: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or ""

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} (Details: {self.details})"
        return self.message


class JSONParseError(JSONConfigDoctorError):
    """Raised when JSON text fails to parse syntactically."""

    def __init__(self, message: str, line: int = 1, column: int = 1, details: str | None = None) -> None:
        super().__init__(message, details)
        self.line = line
        self.column = column

    def __str__(self) -> str:
        return f"Line {self.line}, Col {self.column}: {self.message}"


class ValidationError(JSONConfigDoctorError):
    """Raised during schema or semantic validation failure."""

    def __init__(self, message: str, path: str = "$", severity: str = "ERROR", details: str | None = None) -> None:
        super().__init__(message, details)
        self.path = path
        self.severity = severity


class ComparisonError(JSONConfigDoctorError):
    """Raised during failure in comparing two JSON configurations."""
    pass


class CorrectionError(JSONConfigDoctorError):
    """Raised when an auto-correction cannot be executed safely."""
    pass


class ProfileError(JSONConfigDoctorError):
    """Raised when a validation profile is missing, corrupted, or invalid."""
    pass


class FileIOError(JSONConfigDoctorError):
    """Raised when reading or writing a file fails."""
    pass

