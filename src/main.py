"""Main application entry point for JSON Config Doctor."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.gui.app import run_app


def main() -> int:
    """Main execution function."""
    if "--version" in sys.argv:
        from config.settings import get_settings
        settings = get_settings()
        if sys.stdout:
            sys.stdout.write(f"{settings.app_name} v{settings.app_version}\n")
            sys.stdout.flush()
        return 0

    if "--verify-startup" in sys.argv:
        from config.settings import APP_ICON_PNG, PROFILES_DIR, get_settings
        from src.core.parser import JSONLoader
        from src.core.profile_manager import ProfileManager
        from src.core.validator import JSONValidator
        from src.utils.logger import get_logger

        logger = get_logger("StartupVerifier")
        pm = ProfileManager()
        profiles = pm.list_profiles()
        logger.info("Found profiles: %s", profiles)
        assert len(profiles) > 0, "No profiles found!"
        assert "solar_inverter_profile.json" in profiles, "Default profile missing!"

        # Test validator engine in headless mode
        validator = JSONValidator(pm)
        data, err = JSONLoader.parse_string('{"parameters": [{"id": 1, "tagName": "Temp"}]}')
        assert err is None, f"Parse error: {err}"
        res = validator.validate_data(data, profile_name="solar_inverter_profile.json")
        logger.info("Startup self-check passed. Issues found: %d", len(res.issues))
        if sys.stdout:
            sys.stdout.write("SELF_CHECK_SUCCESS\n")
            sys.stdout.flush()
        return 0

    return run_app()


if __name__ == "__main__":
    sys.exit(main())

