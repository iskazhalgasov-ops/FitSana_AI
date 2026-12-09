@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto missing
".venv\Scripts\python.exe" -X utf8 -m unittest discover -s tests -v
set "fitsana_result=%errorlevel%"
pause
exit /b %fitsana_result%
:missing
echo Run INSTALL.bat first.
pause
exit /b 1
