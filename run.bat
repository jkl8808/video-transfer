@echo off
setlocal
cd /d "%~dp0"
title VideoTransfer

if exist ".venv\Scripts\python.exe" goto run

echo.
echo ============================================
echo   VideoTransfer first run: setting up
echo ============================================
echo.

if exist ".venv" (
    echo Removing incompatible .venv ...
    rmdir /s /q ".venv"
)

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -m venv .venv
) else (
    where python >nul 2>nul
    if errorlevel 1 goto nopython
    python -m venv .venv
)

if not exist ".venv\Scripts\python.exe" goto venvfail

echo Installing dependencies, this may take a few minutes ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto pipfail

:run
if not exist ".venv\Scripts\pythonw.exe" goto runconsole
start "" ".venv\Scripts\pythonw.exe" main.py %*
exit /b 0

:runconsole
start "" ".venv\Scripts\python.exe" main.py %*
exit /b 0

:nopython
echo.
echo [ERROR] Python was not found.
echo Install Python 3.10+ and enable "Add Python to PATH".
echo Download: https://www.python.org/downloads/
echo.
pause
exit /b 1

:venvfail
echo.
echo [ERROR] Failed to create the virtual environment.
echo Make sure Python 3.10+ is installed and this folder is writable.
echo.
pause
exit /b 1

:pipfail
echo.
echo [ERROR] Failed to install dependencies.
echo Check your network, or run manually:
echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
pause
exit /b 1
