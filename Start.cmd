@echo off
cd /d "%~dp0"
python -X utf8 desktop.py
if errorlevel 1 pause
