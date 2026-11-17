@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  set "PORTFOLIO_PY=.venv\Scripts\python.exe"
) else (
  where py >nul 2>nul
  if errorlevel 1 (set "PORTFOLIO_PY=python") else (set "PORTFOLIO_PY=py -3")
)
%PORTFOLIO_PY% app.py --demo --output output
if errorlevel 1 (
  echo Run setup_windows.bat first, then try again.
  pause
  exit /b 1
)
start "" "%CD%\output\report.html"
pause
