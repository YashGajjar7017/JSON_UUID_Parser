# JSON Config Doctor

Professional Windows desktop application designed to validate, compare, detect irregularities in, and safely correct JSON configuration files (with specialized built-in profiles for solar PV inverters and energy meters).

---

## Quick Start (How to Launch Manually)

### Method 1: One-Click Launcher (Easiest)
Simply double-click the **`start_app.bat`** file located in this project folder.

### Method 2: Command Line (PowerShell or Command Prompt)
Open PowerShell or Command Prompt in this folder (`c:\Users\Admin\OneDrive\Desktop\Json validator`) and execute:

```powershell
.\.venv\Scripts\python.exe run.py
```

Or activate the virtual environment first:
```powershell
.\.venv\Scripts\activate
python run.py
```

---

## Features & Navigation Overview

The application features a modern dark theme and responsive sidebar navigation:

1. **Dashboard**: High-level overview displaying real-time metrics, system health, active validation profile, and quick-action navigation buttons.
2. **JSON Validator**: Single-file inspector with drag-and-drop support, schema validation, and semantic rule checks (detecting duplicate IDs, tagNames, missing keys, and out-of-range values).
3. **JSON Comparator**: Dual-file inspector comparing structural and value differences between a Reference JSON and a Target JSON, utilizing key-aligned array matching.
4. **Auto-Corrector**: Safe, non-destructive repair tool that resolves whitespace irregularities, unambiguously coerces data types, and restores missing parameters from a reference file with full before-and-after preview.
5. **Validation Rules**: Profile viewer and editor allowing dynamic customization of validation profiles.
6. **Reports**: Audit trail and exporter for shareable HTML and JSON audit reports.
7. **Settings**: Centralized application preferences (theme, default profile, auto-backup settings).

---

## Project Structure

```
Json validator/
├── sample_data/               # Pre-built sample solar inverter configs
├── profiles/                  # Validation profiles (JSON schema + rules)
│   ├── base_profile.json
│   └── solar_inverter_profile.json
├── config/                    # Centralized settings management
├── logs/                      # Rotating application audit logs
├── src/
│   ├── core/                  # Pure domain logic (Parser, Validator, Diff, Corrector)
│   ├── gui/                   # PySide6 desktop UI (MainWindow, Components, Pages)
│   └── utils/                 # File I/O, atomic writes, and logging
├── tests/                     # Automated pytest suite
├── run.py                     # Root launcher
├── start_app.bat              # One-click Windows launcher
└── requirements.txt           # Project dependencies
```

---

## Running Automated Tests

To run the automated test suite:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

