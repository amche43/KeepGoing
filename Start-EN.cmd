@echo off
cd /d "%~dp0"
if exist KeepGoingDesktop.exe (
 start "" KeepGoingDesktop.exe --en
) else (
 python -X utf8 desktop.py --en
)
