@echo off
REM Set UTF-8 encoding
chcp 65001 >nul 2>&1

REM Go to project directory
cd /d "%~dp0"

echo ========================================
echo UDP Capture GUI - Windows Edition
echo ========================================
echo.
echo Starting application...
echo.

REM Set Python encoding
set PYTHONIOENCODING=utf-8

REM Start GUI
python udp_capture_gui.py

if %errorlevel% neq 0 (
    echo.
    echo Application exited with error!
    echo.
    pause
)
