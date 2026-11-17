@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (set "PORTFOLIO_PY=python") else (set "PORTFOLIO_PY=py -3")
%PORTFOLIO_PY% -c "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ required'"
if errorlevel 1 goto failed
if not exist ".venv\Scripts\python.exe" %PORTFOLIO_PY% -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Setup complete. Double-click run_windows.bat.
pause
exit /b 0
:failed
echo Install Python 3.10 or newer and try again.
pause
exit /b 1
