@echo off
REM ═══════════════════════════════════════════════════════════════
REM  Kids Video Pipeline — Windows Launcher
REM  This file is called by Windows Task Scheduler daily.
REM ═══════════════════════════════════════════════════════════════

REM Change to the pipeline directory
cd /d "%~dp0"

REM Activate your Python virtual environment
REM Update this path to match YOUR venv location:
call "%~dp0venv\Scripts\activate.bat"

REM Run the pipeline
echo [%date% %time%] Starting Kids Video Pipeline...
python pipeline.py

REM Log exit code
echo [%date% %time%] Pipeline exited with code %ERRORLEVEL%

REM Deactivate venv
deactivate
