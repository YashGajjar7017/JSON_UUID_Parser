@echo off
title JSON Config Doctor
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Error: Python virtual environment not found in .venv
    echo Please ensure the project setup is complete.
    pause
    exit /b 1
)

echo Starting JSON Config Doctor...
".venv\Scripts\python.exe" run.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Application exited with error code %ERRORLEVEL%.
    pause
)

