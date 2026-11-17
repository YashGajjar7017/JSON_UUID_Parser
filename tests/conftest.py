"""Pytest test fixtures for JSON Config Doctor."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.core.profile_manager import ProfileManager
from src.core.validator import JSONValidator


@pytest.fixture
def profile_manager() -> ProfileManager:
    return ProfileManager()


@pytest.fixture
def validator(profile_manager: ProfileManager) -> JSONValidator:
    return JSONValidator(profile_manager=profile_manager)

