@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto dependencies
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -m venv .venv
goto check
:python
python -m venv .venv
:check
if errorlevel 1 goto failed
:dependencies
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Installation complete. Open START.bat to run FitSana AI.
pause
exit /b 0
:failed
echo Installation failed. Install Python 3.10+ and check your internet connection.
pause
exit /b 1
