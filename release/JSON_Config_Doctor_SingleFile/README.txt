================================================================================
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
     %LOCALAPPDATA%\JSONConfigDoctor\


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
  * In Single-File mode: Check "%LOCALAPPDATA%\JSONConfigDoctor\logs\app.log".
- Backups:
  When overwriting files, JSON Config Doctor creates timestamped backup copies:
  filename.YYYYMMDD_HHMMSS.bak adjacent to the target file.
================================================================================
