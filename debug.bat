@echo off
setlocal
cd /d "%~dp0"
title VideoTransfer - Debug

if not exist ".venv\Scripts\python.exe" (
    echo No .venv found. Please run run.bat first.
    pause
    exit /b 1
)

set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" main.py %*
echo.
echo ============================================
echo Program exited with code %errorlevel%
echo If there is an error above, please copy it.
echo ============================================
pause
