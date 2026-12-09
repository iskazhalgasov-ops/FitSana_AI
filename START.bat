@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto missing
".venv\Scripts\python.exe" -X utf8 desktop.py
if errorlevel 1 pause
exit /b
:missing
echo Run INSTALL.bat first to install Python dependencies.
pause
exit /b 1
