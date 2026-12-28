@echo off
title Competitor Intel
rem One click: starts Competitor Intel (if it is not running yet) and opens it in your browser.
rem Keep this window open while you use the app. Close it to stop the app.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
if "%INTEL_PORT%"=="" set INTEL_PORT=8790

curl -s -o nul -m 3 http://127.0.0.1:%INTEL_PORT%/
if %errorlevel%==0 (
  echo Competitor Intel is already running. Opening it...
  start "" http://localhost:%INTEL_PORT%
  timeout /t 3 >nul
  exit /b
)

echo Starting Competitor Intel on http://localhost:%INTEL_PORT% ...
echo Keep this window open while you use the app. Close it to stop the app.
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep 5; Start-Process http://localhost:%INTEL_PORT%"
uv run python app.py
echo.
echo The app stopped. If you saw an error above, check that uv is installed.
pause
