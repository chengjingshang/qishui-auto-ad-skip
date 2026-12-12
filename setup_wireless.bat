@echo off
cd /d "%~dp0"
title Wireless ADB Setup

set "ROOT=%~dp0"
set "PATH=%ROOT%platform-tools;%PATH%"

echo ========================================
echo Wireless ADB Setup (USB needed once)
echo ========================================
echo.
echo 1. Phone and PC on same Wi-Fi
echo 2. USB debugging ON, plug cable
echo 3. After success, unplug and use start.bat
echo.

if not exist "%ROOT%platform-tools\adb.exe" (
  echo [ERROR] Missing platform-tools\adb.exe
  pause
  exit /b 1
)

if exist "%ROOT%.venv\Scripts\python.exe" (
  "%ROOT%.venv\Scripts\python.exe" "%ROOT%wireless_adb.py" setup
) else (
  python "%ROOT%wireless_adb.py" setup
)

echo.
pause