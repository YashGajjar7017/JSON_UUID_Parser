"""Automated PyInstaller Build and Release Packaging for JSON Config Doctor.

Produces two distribution formats:
1. Version 1: Portable folder (JSON_Config_Doctor_Portable)
2. Version 2: Single-file Windows EXE (JSON_Config_Doctor_SingleFile)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build"
RELEASE_DIR = PROJECT_ROOT / "release"
ICON_PATH = PROJECT_ROOT / "assets" / "icons" / "app_icon.ico"
RUN_SCRIPT = PROJECT_ROOT / "run.py"


def generate_readme() -> str:
    """Generate the user-facing README documentation."""
    return """================================================================================
JSON Config Doctor - Professional Desktop JSON Health & Auto-Correction Suite
Version: 1.0.0
Target Platform: Windows 10 & Windows 11 (64-bit)
================================================================================

1. OVERVIEW
--------------------------------------------------------------------------------
JSON Config Doctor is an offline, standalone desktop application engineered for
industrial telemetry configuration validation, schema comparison, and safe,
non-destructive auto-correction.

It was designed specifically for complex JSON configurations such as Solar Meter
and Inverter register mappings, while supporting general JSON data types and schemas.

KEY CAPABILITIES:
- 100% Offline: Operates with zero internet connectivity. No cloud dependency.
- Zero External Python: Runs as a self-contained native Windows application.
- Privacy & Security: No AI API keys, developer tokens, or accounts required.
  Your industrial data never leaves your computer.
- Safe Auto-Correction: Rule-based (Mode 1) and Reference-based (Mode 2) engines
  with difference previews, non-destructive saves, and automatic backups (.bak).


2. PACKAGE CONTENTS & VERSIONS
--------------------------------------------------------------------------------
This release package provides two distribution options:

A) PORTABLE FOLDER (JSON_Config_Doctor_Portable)
   - Recommended for USB drives, offline maintenance laptops, and shared network
     folders where no administrator installation is desired.
   - Contains:
     * JSON_Config_Doctor.exe (Main executable)
     * _internal/ (Embedded Python runtime and PySide6 Qt libraries)
     * profiles/ (Validation profiles and schema definitions)
     * assets/ (Application icons and branding)
     * config/ (Default configuration settings)
   - How to run: Simply double-click "JSON_Config_Doctor.exe".

B) SINGLE-FILE EXECUTABLE (JSON_Config_Doctor_SingleFile)
   - Recommended for quick email or chat sharing as a single portable file.
   - Contains:
     * JSON_Config_Doctor.exe (All-in-one standalone executable)
   - How to run: Double-click "JSON_Config_Doctor.exe".
   - Note: On first launch, the single-file executable extracts required runtime
     components to Windows %TEMP% and initializes user profiles and settings in:
     %LOCALAPPDATA%\\JSONConfigDoctor\\


3. QUICK START GUIDE
--------------------------------------------------------------------------------
1. Launch JSON_Config_Doctor.exe by double-clicking it.
2. Dashboard:
   - View real-time validation metrics, recent files, and quick navigation cards.
3. Validator Page:
   - Click "Browse JSON File" or drag-and-drop a JSON file into the drop zone.
   - Select your validation profile (e.g., "solar_inverter_profile.json").
   - Click "Validate JSON". Review any detected syntax, structural, type, or
     semantic issues in the categorized findings table.
   - Click "Export Report" to generate an audit report in JSON, CSV, or Text format.
   - Click "Fix in Auto-Corrector..." to automatically forward issues to the repair engine.
4. Comparator Page:
   - Select a Reference JSON (known gold-standard) and a Target JSON (modified file).
   - Click "Compare JSON Files".
   - View side-by-side synchronized difference trees and highlighted code diffs.
   - Click "Fix in Auto-Corrector..." to transfer detected modifications directly
     into Mode 2 Reference-Based Correction.
5. Auto-Corrector Page:
   - Mode 1 (Rule-Based): Automatically fixes type coercions, restores configured
     default fields, and normalizes JSON formatting safely.
   - Mode 2 (Reference-Based): Compares target against gold-standard reference.
     Select individual changes (restore missing fields, revert modified values,
     recover deleted parameter objects, correct data types) via interactive checkboxes.
   - Click "Preview Changes" to inspect the unified diff before modifying anything.
   - Click "Save Corrected Copy" (writes a new file such as myfile_corrected.json)
     or "Overwrite Original" (creates a timestamped .bak backup first).
6. Validation Rules Page:
   - Visual schema editor: Customize required fields, allowed data types, defaults,
     and uniqueness constraints without writing code.
   - Import/export custom validation profile JSON files.
7. Settings Page:
   - Switch between Dark and Light themes.
   - Configure default output directories and automatic backup preferences.


4. SYSTEM REQUIREMENTS
--------------------------------------------------------------------------------
- Operating System: Windows 10 (64-bit) or Windows 11 (64-bit).
- Architecture: x86_64 / AMD64.
- RAM: 512 MB minimum (1 GB recommended).
- Disk Space: ~150 MB free space.
- Display Resolution: 1280x720 or higher recommended.
- Python Installation: NOT REQUIRED.
- Internet Connection: NOT REQUIRED.


5. HOW TO SHARE THIS APPLICATION
--------------------------------------------------------------------------------
To distribute JSON Config Doctor to colleagues, engineers, or field technicians:

Method 1: Distribute the Portable ZIP
1. Copy "JSON_Config_Doctor_v1.0.0_Portable.zip".
2. Share via USB drive, local network share, or company intranet.
3. The recipient extracts the ZIP and double-clicks "JSON_Config_Doctor.exe".
   No setup or installer needed.

Method 2: Distribute the Single-File EXE
1. Copy "JSON_Config_Doctor_SingleFile/JSON_Config_Doctor.exe" (or the SingleFile ZIP).
2. Send via email, Slack, Teams, or cloud storage.
3. The recipient saves the EXE anywhere (Desktop, Downloads, USB) and double-clicks it.

Windows SmartScreen Note:
If Windows Defender SmartScreen displays "Windows protected your PC" on first launch
(common for newly packaged software without an expensive commercial code-signing certificate):
1. Click "More info".
2. Click "Run anyway".
The application is 100% clean, verified, and runs entirely locally.


6. TROUBLESHOOTING & AUDIT LOGS
--------------------------------------------------------------------------------
- Log Files:
  * In Portable mode: Check the "logs/app.log" file inside the portable directory.
  * In Single-File mode: Check "%LOCALAPPDATA%\\JSONConfigDoctor\\logs\\app.log".
- Backups:
  When overwriting files, JSON Config Doctor creates timestamped backup copies:
  filename.YYYYMMDD_HHMMSS.bak adjacent to the target file.
================================================================================
"""


def build_version_1_portable():
    """Build Version 1: Portable onedir distribution."""
    print("\n" + "=" * 70)
    print("STEP 1: Building Version 1 - Portable Folder (onedir)")
    print("=" * 70)

    portable_dist = DIST_DIR / "portable"
    portable_build = BUILD_DIR / "portable"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name=JSON_Config_Doctor",
        f"--icon={ICON_PATH}",
        "--add-data=assets;assets",
        "--add-data=profiles;profiles",
        "--add-data=config;config",
        f"--distpath={portable_dist}",
        f"--workpath={portable_build}",
        str(RUN_SCRIPT),
    ]

    print(f"Running PyInstaller for Portable onedir...")
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"Portable build failed with exit code {result.returncode}")

    exe_path = portable_dist / "JSON_Config_Doctor" / "JSON_Config_Doctor.exe"
    if not exe_path.exists():
        raise FileNotFoundError(f"Expected executable not found at {exe_path}")

    print(f"SUCCESS: Portable version built at {exe_path}")
    return exe_path


def build_version_2_singlefile():
    """Build Version 2: Single-file Windows EXE distribution."""
    print("\n" + "=" * 70)
    print("STEP 2: Building Version 2 - Single-File Windows EXE (onefile)")
    print("=" * 70)

    single_dist = DIST_DIR / "singlefile"
    single_build = BUILD_DIR / "singlefile"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name=JSON_Config_Doctor",
        f"--icon={ICON_PATH}",
        "--add-data=assets;assets",
        "--add-data=profiles;profiles",
        "--add-data=config;config",
        f"--distpath={single_dist}",
        f"--workpath={single_build}",
        str(RUN_SCRIPT),
    ]

    print(f"Running PyInstaller for Single-File EXE...")
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"Single-file build failed with exit code {result.returncode}")

    exe_path = single_dist / "JSON_Config_Doctor.exe"
    if not exe_path.exists():
        raise FileNotFoundError(f"Expected executable not found at {exe_path}")

    print(f"SUCCESS: Single-file version built at {exe_path}")
    return exe_path


def assemble_release():
    """Assemble the release directory with both distribution versions and documentation."""
    print("\n" + "=" * 70)
    print("STEP 3: Assembling Release Directory")
    print("=" * 70)

    if RELEASE_DIR.exists():
        try:
            shutil.rmtree(RELEASE_DIR)
        except Exception as e:
            print(f"Note: Could not completely remove existing release dir: {e}")

    RELEASE_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Package Portable Version
    release_portable = RELEASE_DIR / "JSON_Config_Doctor_Portable"
    built_portable_src = DIST_DIR / "portable" / "JSON_Config_Doctor"
    print(f"Copying portable distribution to {release_portable}...")
    shutil.copytree(built_portable_src, release_portable)

    # Ensure top-level profiles folder exists in portable directory for easy user discovery
    portable_profiles = release_portable / "profiles"
    portable_profiles.mkdir(parents=True, exist_ok=True)
    for p in (PROJECT_ROOT / "profiles").glob("*.json"):
        shutil.copy2(p, portable_profiles / p.name)

    # 2. Package Single-File Version
    release_single = RELEASE_DIR / "JSON_Config_Doctor_SingleFile"
    release_single.mkdir(parents=True, exist_ok=True)
    built_single_src = DIST_DIR / "singlefile" / "JSON_Config_Doctor.exe"
    print(f"Copying single-file executable to {release_single}...")
    shutil.copy2(built_single_src, release_single / "JSON_Config_Doctor.exe")

    # 3. Create README.txt files
    readme_content = generate_readme()
    (RELEASE_DIR / "README.txt").write_text(readme_content, encoding="utf-8")
    (release_portable / "README.txt").write_text(readme_content, encoding="utf-8")
    (release_single / "README.txt").write_text(readme_content, encoding="utf-8")
    print("Generated README.txt across all release targets.")

    # 4. Create ZIP archives for easy sharing
    print("Creating ZIP archives for distribution...")
    portable_zip = shutil.make_archive(
        base_name=str(RELEASE_DIR / "JSON_Config_Doctor_v1.0.0_Portable"),
        format="zip",
        root_dir=str(RELEASE_DIR),
        base_dir="JSON_Config_Doctor_Portable",
    )
    single_zip = shutil.make_archive(
        base_name=str(RELEASE_DIR / "JSON_Config_Doctor_v1.0.0_SingleFile"),
        format="zip",
        root_dir=str(RELEASE_DIR),
        base_dir="JSON_Config_Doctor_SingleFile",
    )

    print(f"Created Portable ZIP: {portable_zip}")
    print(f"Created SingleFile ZIP: {single_zip}")


def verify_executable(exe_path: Path, label: str):
    """Run an isolated headless startup self-check on the packaged executable."""
    print(f"\nVerifying {label} at: {exe_path}")
    assert exe_path.exists(), f"Executable does not exist: {exe_path}"
    file_size_mb = exe_path.stat().st_size / (1024 * 1024)
    print(f"File size: {file_size_mb:.2f} MB")

    # Run from a different working directory (e.g., system root or parent) to ensure no CWD reliance
    temp_test_dir = PROJECT_ROOT / "dist" / "cwd_test"
    temp_test_dir.mkdir(parents=True, exist_ok=True)

    print(f"Executing self-test from independent working directory: {temp_test_dir}...")
    proc = subprocess.run(
        [str(exe_path), "--verify-startup"],
        cwd=str(temp_test_dir),
        capture_output=True,
        text=True,
        timeout=30,
    )

    print(f"Process exited with code: {proc.returncode}")
    if proc.stdout:
        print(f"STDOUT:\n{proc.stdout}")
    if proc.stderr:
        print(f"STDERR:\n{proc.stderr}")

    if proc.returncode != 0:
        raise RuntimeError(f"Self-check verification failed for {label} (exit code {proc.returncode})")

    print(f"VERIFICATION PASSED: {label} boots up and executes engine checks successfully!")


def main():
    """Main build sequence."""
    print("=================================================================")
    print("JSON CONFIG DOCTOR - STANDALONE DISTRIBUTION BUILDER")
    print("=================================================================")

    # Step 1: Build Portable
    portable_exe = build_version_1_portable()

    # Step 2: Build SingleFile
    single_exe = build_version_2_singlefile()

    # Step 3: Assemble Release
    assemble_release()

    # Step 4: Verify Both Targets Independently
    release_portable_exe = RELEASE_DIR / "JSON_Config_Doctor_Portable" / "JSON_Config_Doctor.exe"
    release_single_exe = RELEASE_DIR / "JSON_Config_Doctor_SingleFile" / "JSON_Config_Doctor.exe"

    verify_executable(release_portable_exe, "Version 1 (Portable Folder)")
    verify_executable(release_single_exe, "Version 2 (Single-File EXE)")

    print("\n" + "=" * 70)
    print("ALL BUILDS AND VERIFICATIONS COMPLETED SUCCESSFULLY!")
    print(f"Release files ready in: {RELEASE_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()
