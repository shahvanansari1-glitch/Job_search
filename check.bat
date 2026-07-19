@echo off
REM ============================================================
REM  Preflight only - verifies everything is set up correctly
REM  without searching or applying. Double-click to run.
REM ============================================================
cd /d "%~dp0"
echo Running prerequisite check...
python preflight.py
echo.
echo Press any key to close.
pause >nul
