@echo off
REM ============================================================
REM  Job Auto-Apply Bot - manual launcher (Windows)
REM  Double-click this file whenever you want to run a job check.
REM  It runs the prerequisite check first, then searches + review-applies.
REM ============================================================
cd /d "%~dp0"
echo Starting job check (review mode)...
python main.py
echo.
echo Done. Press any key to close.
pause >nul
