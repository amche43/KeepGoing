@echo off
cd /d "%~dp0"
if exist KeepGoingDesktop.exe (
 start "" KeepGoingDesktop.exe --zh
) else (
 python -X utf8 desktop.py --zh
)
