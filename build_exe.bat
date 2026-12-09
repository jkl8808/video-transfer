@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Please run run.bat once first to set up the environment.
    pause
    exit /b 1
)

echo Installing build tools ...
".venv\Scripts\python.exe" -m pip install pyinstaller
if errorlevel 1 goto fail

echo Building VideoTransfer.exe ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name VideoTransfer --icon app.ico --paths . main.py
if errorlevel 1 goto fail

copy /y config.json dist\config.json >nul

echo.
echo Running smoke test ...
start /wait "" "dist\VideoTransfer.exe" --smoke-test
if errorlevel 1 goto smokefail

echo.
echo Build finished: dist\VideoTransfer.exe
echo Copy the whole dist folder (exe + config.json) to any writable folder.
pause
exit /b 0

:smokefail
echo.
echo [ERROR] The exe was built but failed to start.
echo Run it from a console to see the error, and check startup-error.log.
pause
exit /b 1

:fail
echo.
echo Build failed. See the messages above.
pause
exit /b 1
