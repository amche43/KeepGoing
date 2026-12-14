@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if exist "%~dp0KeepGoingDesktop.exe" (
    start "" "%~dp0KeepGoingDesktop.exe"
) else (
    python -X utf8 desktop.py
)
if errorlevel 1 (
    echo KeepGoing failed to start. Check the extracted files or Python installation.
    pause
    exit /b 1
)
