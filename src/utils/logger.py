"""Centralized logging system for JSON Config Doctor.

Provides structured logging to both console and a rotating log file
to ensure complete auditability and troubleshooting without crashing.
"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

# Base directories
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _resolve_logs_dir() -> Path:
    """Determine the appropriate logs directory for frozen or dev execution."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent.resolve()
        # In onefile mode, _MEIPASS is extracted to a temp folder away from exe_dir
        if hasattr(sys, "_MEIPASS"):
            try:
                meipass = Path(sys._MEIPASS).resolve()
                if meipass != exe_dir and meipass != exe_dir / "_internal" and meipass.parent != exe_dir:
                    appdata = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JSONConfigDoctor"
                    return appdata / "logs"
            except Exception:
                pass

        # In portable onedir mode, log next to executable if writable
        try:
            test = exe_dir / ".write_test"
            test.touch()
            test.unlink()
            return exe_dir / "logs"
        except (PermissionError, OSError):
            appdata = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JSONConfigDoctor"
            return appdata / "logs"

    return _PROJECT_ROOT / "logs"


_LOGS_DIR = _resolve_logs_dir()

_INITIALIZED = False


def setup_logging(
    level: int = logging.INFO,
    log_file_name: str = "app.log",
    max_bytes: int = 5 * 1024 * 1024,  # 5 MB
    backup_count: int = 3,
) -> None:
    """Initialize the application-wide logging configuration."""
    global _INITIALIZED
    if _INITIALIZED:
        return

    try:
        _LOGS_DIR.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        print(f"Warning: Failed to create logs directory at {_LOGS_DIR}: {err}", file=sys.stderr)

    log_path = _LOGS_DIR / log_file_name

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Clean existing handlers if any
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] [%(name)s:%(lineno)d]: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # Rotating File Handler
    try:
        file_handler = RotatingFileHandler(
            filename=str(log_path),
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except Exception as err:
        print(f"Warning: Failed to setup file logger at {log_path}: {err}", file=sys.stderr)

    _INITIALIZED = True
    root_logger.info("Logging initialized successfully. Log file: %s", log_path)


def get_logger(name: str) -> logging.Logger:
    """Return a logger instance configured with application standards."""
    if not _INITIALIZED:
        setup_logging()
    return logging.getLogger(name)

