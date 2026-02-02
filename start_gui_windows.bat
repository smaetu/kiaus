@echo off
REM UDP Capture GUI - Windows Launcher

REM Change to script directory
cd /d "%~dp0"

echo ========================================
echo UDP Capture GUI - Windows Edition
echo ========================================
echo.

REM Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found
    echo.
    echo Install Python from https://www.python.org/
    pause
    exit /b 1
)

REM Check dumpcap
where dumpcap >nul 2>&1
if %errorlevel% neq 0 (
    echo WARNING: dumpcap not found in PATH
    echo.
    echo Install Wireshark from https://www.wireshark.org/
    echo Or run from c:\Wireshark directory
    echo.
)

REM Check Python dependencies
echo Checking dependencies...
python -c "import PyQt5" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing PyQt5...
    pip install PyQt5
)

python -c "import scapy" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing Scapy...
    pip install scapy
)

echo.
echo Starting application...
echo.

REM Set encoding
set PYTHONIOENCODING=utf-8

REM Start GUI
python udp_capture_gui.py

if %errorlevel% neq 0 (
    echo.
    echo Application exited with error
    pause
)
