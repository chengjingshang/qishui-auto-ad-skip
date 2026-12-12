@echo off
cd /d "%~dp0"
title Qishui Auto Ads

set "ROOT=%~dp0"
set "CACHE=%ROOT%cache"
set "PIP_CACHE_DIR=%CACHE%\pip"
set "TEMP=%CACHE%\tmp"
set "TMP=%CACHE%\tmp"
set "HOME=%CACHE%"
set "XDG_CACHE_HOME=%CACHE%\xdg"
set "RAPIDOCR_MODEL_DIR=%CACHE%\rapidocr_models"
set "PATH=%ROOT%platform-tools;%PATH%"

if not exist "%CACHE%\tmp" mkdir "%CACHE%\tmp"

echo ========================================
echo Qishui Music Auto Ads
echo ========================================
echo.

if not exist "%ROOT%.venv\Scripts\python.exe" (
  echo [INFO] Local venv missing, running install.bat ...
  call "%ROOT%install.bat"
  if not exist "%ROOT%.venv\Scripts\python.exe" (
    echo [ERROR] Install failed
    pause
    exit /b 1
  )
)

if not exist "%ROOT%platform-tools\adb.exe" (
  echo [INFO] Downloading ADB ...
  "%ROOT%.venv\Scripts\python.exe" "%ROOT%setup_adb.py"
)

echo [CHECK] Wireless/USB device ...
"%ROOT%.venv\Scripts\python.exe" "%ROOT%wireless_adb.py" reconnect
"%ROOT%platform-tools\adb.exe" devices
echo.

echo [START] qishui_auto.py
echo Stop with Ctrl + C
echo.
"%ROOT%.venv\Scripts\python.exe" "%ROOT%qishui_auto.py"

echo.
echo Script exited.
pause