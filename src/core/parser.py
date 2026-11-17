"""JSON loading, position-aware parsing, and syntax inspection."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

from src.core.exceptions import JSONParseError
from src.utils.file_io import read_text_safe, read_text_with_encoding
from src.utils.logger import get_logger

logger = get_logger(__name__)


class JSONLoader:
    """Handles loading and parsing of JSON data with detailed error reporting."""

    @staticmethod
    def parse_string(raw_text: str) -> Tuple[Any, JSONParseError | None]:
        """Parse raw JSON string into Python objects.

        Returns:
            (parsed_data, error): error is None when parsing succeeds.
        """
        if not raw_text.strip():
            return None, JSONParseError("Document is empty", line=1, column=1)

        try:
            data = json.loads(raw_text)
            return data, None
        except json.JSONDecodeError as err:
            logger.debug("JSON syntax error: %s", err)
            friendly_msg = JSONLoader._format_decode_error(err)
            return None, JSONParseError(
                message=friendly_msg,
                line=err.lineno,
                column=err.colno,
                details=str(err),
            )
        except Exception as err:
            logger.error("Unexpected error parsing JSON: %s", err)
            return None, JSONParseError(
                message=f"Unexpected parser failure: {err}",
                line=1,
                column=1,
            )

    @staticmethod
    def load_file(file_path: str | Path) -> Tuple[Any, str, JSONParseError | None]:
        """Read a file and parse its JSON content.

        Returns:
            (parsed_data, raw_text, error)
        """
        raw_text, read_err = read_text_safe(file_path)
        if read_err:
            return None, "", JSONParseError(message=read_err, line=1, column=1)

        data, parse_err = JSONLoader.parse_string(raw_text)
        return data, raw_text, parse_err

    @staticmethod
    def load_file_with_encoding(file_path: str | Path) -> Tuple[Any, str, str, JSONParseError | None]:
        """Read a file and parse its JSON content while returning detected encoding.

        Returns:
            (parsed_data, raw_text, encoding, error)
        """
        raw_text, encoding, read_err = read_text_with_encoding(file_path)
        if read_err:
            return None, "", encoding, JSONParseError(message=read_err, line=1, column=1)

        data, parse_err = JSONLoader.parse_string(raw_text)
        return data, raw_text, encoding, parse_err

    @staticmethod
    def _format_decode_error(err: json.JSONDecodeError) -> str:
        """Translate raw json error messages into user-friendly explanations."""
        msg = err.msg.lower()
        if "expecting property name enclosed in double quotes" in msg:
            return "Missing double quotes around property name, or trailing comma found"
        if "expecting ':' delimiter" in msg:
            return "Missing colon (:) after property name"
        if "expecting value" in msg:
            return "Expected a value (number, string, object, array, or boolean)"
        if "unterminated string starting at" in msg:
            return "Unclosed string literal: missing closing double quote"
        if "extra data" in msg:
            return "Extra unparsed content found after the root JSON structure"
        return f"Syntax error: {err.msg}"

