"""Application configuration and persistent user settings management."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, List

from src.utils.logger import get_logger

logger = get_logger(__name__)


def is_onefile_bundle() -> bool:
    """Return True if running inside a PyInstaller single-file bundle."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        try:
            meipass = Path(sys._MEIPASS).resolve()
            exe_dir = Path(sys.executable).parent.resolve()
            # In onedir mode, _MEIPASS is either exe_dir or exe_dir / "_internal"
            if meipass == exe_dir or meipass == exe_dir / "_internal" or meipass.parent == exe_dir:
                return False
            return True
        except Exception:
            return True
    return False


def get_bundle_dir() -> Path:
    """Return the read-only directory containing bundled assets and defaults."""
    if getattr(sys, "frozen", False):
        if hasattr(sys, "_MEIPASS"):
            return Path(sys._MEIPASS).resolve()
        return Path(sys.executable).parent.resolve()
    return Path(__file__).resolve().parent.parent


def get_app_dir() -> Path:
    """Return the persistent directory for configurations, profiles, and logs."""
    if getattr(sys, "frozen", False):
        if is_onefile_bundle():
            appdata = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JSONConfigDoctor"
            appdata.mkdir(parents=True, exist_ok=True)
            return appdata

        exe_dir = Path(sys.executable).parent.resolve()
        try:
            # Test if directory next to EXE is writable
            test_file = exe_dir / ".write_test"
            test_file.touch()
            test_file.unlink()
            return exe_dir
        except (PermissionError, OSError):
            appdata = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JSONConfigDoctor"
            appdata.mkdir(parents=True, exist_ok=True)
            return appdata
    return Path(__file__).resolve().parent.parent


BUNDLE_DIR = get_bundle_dir()
APP_DIR = get_app_dir()

# Assets always resolved from bundled resources
ASSETS_DIR = BUNDLE_DIR / "assets"
APP_ICON_PNG = ASSETS_DIR / "icons" / "app_icon.png"
APP_ICON_ICO = ASSETS_DIR / "icons" / "app_icon.ico"

# Default profiles packaged with application
DEFAULT_PROFILES_DIR = BUNDLE_DIR / "profiles"

# Active user-editable profiles directory
PROFILES_DIR = APP_DIR / "profiles"

# Persistent configuration and logs
CONFIG_DIR = APP_DIR / "config"
LOGS_DIR = APP_DIR / "logs"
USER_SETTINGS_PATH = CONFIG_DIR / "user_settings.json"


@dataclass
class AppSettings:
    """Dataclass holding runtime and user preferences."""

    app_name: str = "JSON Config Doctor"
    app_version: str = "1.0.0"
    organization: str = "Industrial JSON Tools"
    theme: str = "dark"
    window_width: int = 1200
    window_height: int = 800
    auto_backup: bool = True
    default_profile: str = "solar_inverter_profile.json"
    default_matching_key: str = "tagName"
    default_output_dir: str = ""
    recent_files: List[str] = field(default_factory=list)
    max_recent_files: int = 10
    font_size: int = 10

    def add_recent_file(self, file_path: str) -> None:
        """Add a path to the recent files list without duplicates."""
        path_str = str(Path(file_path).resolve())
        if path_str in self.recent_files:
            self.recent_files.remove(path_str)
        self.recent_files.insert(0, path_str)
        if len(self.recent_files) > self.max_recent_files:
            self.recent_files = self.recent_files[: self.max_recent_files]
        self.save()

    def save(self) -> bool:
        """Persist settings to disk."""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            data = asdict(self)
            with open(USER_SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            logger.debug("Saved settings to %s", USER_SETTINGS_PATH)
            return True
        except Exception as err:
            logger.error("Failed to save settings: %s", err)
            return False

    @classmethod
    def load(cls) -> AppSettings:
        """Load settings from disk with safe defaults."""
        if not USER_SETTINGS_PATH.exists():
            instance = cls()
            instance.save()
            return instance

        try:
            with open(USER_SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Filter known keys
            valid_keys = {f.name for f in cls.__dataclass_fields__.values()}
            filtered_data = {k: v for k, v in data.items() if k in valid_keys}
            return cls(**filtered_data)
        except Exception as err:
            logger.warning("Could not read settings from %s, using defaults: %s", USER_SETTINGS_PATH, err)
            return cls()


_CURRENT_SETTINGS: AppSettings | None = None


def get_settings() -> AppSettings:
    """Return the cached singleton settings object."""
    global _CURRENT_SETTINGS
    if _CURRENT_SETTINGS is None:
        _CURRENT_SETTINGS = AppSettings.load()
    return _CURRENT_SETTINGS

