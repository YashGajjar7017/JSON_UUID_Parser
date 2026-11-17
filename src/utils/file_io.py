"""Safe file I/O operations with backup and atomic write guarantees."""

from __future__ import annotations

import datetime
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Tuple

from src.utils.logger import get_logger

logger = get_logger(__name__)


def detect_file_encoding(path: str | Path) -> str:
    """Detect file encoding from BOM or byte analysis."""
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        return "utf-8"

    try:
        with open(file_path, "rb") as f:
            raw = f.read(4)
        if raw.startswith(b"\xef\xbb\xbf"):
            return "utf-8-sig"
        if raw.startswith(b"\xff\xfe"):
            return "utf-16-le"
        if raw.startswith(b"\xfe\xff"):
            return "utf-16-be"
    except Exception:
        pass
    return "utf-8"


def read_text_safe(path: str | Path) -> Tuple[str, str | None]:
    """Read a text file with encoding fallbacks (utf-8-sig, utf-8, latin-1).

    Returns:
        (content, error_message): error_message is None on success.
    """
    content, _, err = read_text_with_encoding(path)
    return content, err


def read_text_with_encoding(path: str | Path) -> Tuple[str, str, str | None]:
    """Read a text file with encoding fallbacks and return the detected encoding.

    Returns:
        (content, encoding, error_message): error_message is None on success.
    """
    file_path = Path(path)
    if not file_path.exists():
        return "", "utf-8", f"File does not exist: {file_path}"
    if not file_path.is_file():
        return "", "utf-8", f"Path is not a regular file: {file_path}"

    detected_first = detect_file_encoding(file_path)
    encodings = [detected_first] + [e for e in ["utf-8-sig", "utf-8", "latin-1"] if e != detected_first]
    last_err: Exception | None = None

    for enc in encodings:
        try:
            with open(file_path, "r", encoding=enc) as f:
                content = f.read()
            return content, enc, None
        except UnicodeDecodeError as err:
            last_err = err
            continue
        except Exception as err:
            logger.error("Error reading file %s: %s", file_path, err)
            return "", enc, f"Failed to read file: {err}"

    return "", "utf-8", f"Encoding error reading {file_path}: {last_err}"


def create_backup_file(path: str | Path) -> Tuple[Path | None, str | None]:
    """Create a timestamped backup (.bak) of the given file.

    Returns:
        (backup_path, error_message): error_message is None on success.
    """
    source = Path(path)
    if not source.exists():
        return None, f"Source file does not exist: {source}"

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = source.with_name(f"{source.stem}_backup_{timestamp}{source.suffix}.bak")

    try:
        shutil.copy2(source, backup_path)
        logger.info("Created backup file: %s", backup_path)
        return backup_path, None
    except Exception as err:
        logger.error("Failed to create backup for %s: %s", source, err)
        return None, f"Failed to create backup: {err}"


def write_text_atomic(
    path: str | Path,
    content: str,
    make_backup: bool = True,
    encoding: str = "utf-8",
) -> Tuple[bool, str | None]:
    """Write text atomically by writing to a temporary file in the same directory
    and renaming it, preventing file corruption if interrupted.

    Returns:
        (success, error_message)
    """
    success, _, err = write_text_atomic_ext(path, content, make_backup=make_backup, encoding=encoding)
    return success, err


def write_text_atomic_ext(
    path: str | Path,
    content: str,
    make_backup: bool = True,
    encoding: str = "utf-8",
) -> Tuple[bool, Path | None, str | None]:
    """Write text atomically, returning backup path if created.

    Returns:
        (success, backup_path, error_message)
    """
    target = Path(path)
    target_dir = target.parent
    target_dir.mkdir(parents=True, exist_ok=True)

    backup_path: Path | None = None
    if make_backup and target.exists():
        backup_path, bak_err = create_backup_file(target)
        if bak_err:
            logger.warning("Proceeding with write despite backup warning: %s", bak_err)

    temp_file: str | None = None
    try:
        with tempfile.NamedTemporaryFile("w", dir=target_dir, delete=False, encoding=encoding) as tf:
            temp_file = tf.name
            tf.write(content)
            tf.flush()
            os.fsync(tf.fileno())

        # Atomic replace
        os.replace(temp_file, target)
        logger.info("Successfully wrote atomically to %s with encoding %s", target, encoding)
        return True, backup_path, None
    except Exception as err:
        logger.error("Atomic write failed for %s: %s", target, err)
        if temp_file and os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except OSError:
                pass
        return False, backup_path, str(err)

