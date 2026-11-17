"""Validation Profile Manager for loading, caching, and querying validation profiles."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import DEFAULT_PROFILES_DIR, PROFILES_DIR
from src.core.exceptions import ProfileError
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ProfileManager:
    """Manages validation profile schemas and semantic rule configuration."""

    def __init__(self, profiles_dir: Path | None = None) -> None:
        self.profiles_dir = profiles_dir or PROFILES_DIR
        self._profiles_cache: Dict[str, Dict[str, Any]] = {}
        self.ensure_default_profiles()

    def ensure_default_profiles(self) -> None:
        """Create standard default profiles if they do not exist."""
        try:
            self.profiles_dir.mkdir(parents=True, exist_ok=True)
            if DEFAULT_PROFILES_DIR.exists():
                for profile_file in DEFAULT_PROFILES_DIR.glob("*.json"):
                    dest = self.profiles_dir / profile_file.name
                    if not dest.exists():
                        try:
                            shutil.copy2(profile_file, dest)
                            logger.info("Provisioned default profile %s to %s", profile_file.name, dest)
                        except Exception as copy_err:
                            logger.warning("Could not copy default profile %s: %s", profile_file.name, copy_err)
        except OSError as err:
            logger.error("Failed to create profiles directory: %s", err)

    def list_profiles(self) -> List[str]:
        """Return names of all available JSON profile files."""
        if not self.profiles_dir.exists():
            return []
        return sorted([p.name for p in self.profiles_dir.glob("*.json")])

    def load_profile(self, profile_name: str) -> Dict[str, Any]:
        """Load a profile by file name. Returns dictionary representation."""
        if profile_name in self._profiles_cache:
            return self._profiles_cache[profile_name]

        profile_path = self.profiles_dir / profile_name
        if not profile_path.exists():
            raise ProfileError(f"Profile '{profile_name}' not found at {profile_path}")

        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._profiles_cache[profile_name] = data
            logger.info("Loaded validation profile: %s", profile_name)
            return data
        except Exception as err:
            raise ProfileError(f"Failed to parse profile '{profile_name}': {err}")

    def save_profile(self, profile_name: str, profile_data: Dict[str, Any]) -> bool:
        """Save a new or updated profile to the profiles directory."""
        if not profile_name.endswith(".json"):
            profile_name += ".json"
        target_path = self.profiles_dir / profile_name
        try:
            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(profile_data, f, indent=2)
            self._profiles_cache[profile_name] = profile_data
            logger.info("Saved profile to %s", target_path)
            return True
        except Exception as err:
            logger.error("Failed to save profile %s: %s", profile_name, err)
            raise ProfileError(f"Could not save profile: {err}")

