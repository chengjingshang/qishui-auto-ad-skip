@echo off
cd /d "%~dp0"
title Qishui Setup

set "ROOT=%~dp0"
set "CACHE=%ROOT%cache"
set "PIP_CACHE_DIR=%CACHE%\pip"
set "TEMP=%CACHE%\tmp"
set "TMP=%CACHE%\tmp"
set "HOME=%CACHE%"
set "XDG_CACHE_HOME=%CACHE%\xdg"
set "RAPIDOCR_MODEL_DIR=%CACHE%\rapidocr_models"

if not exist "%CACHE%" mkdir "%CACHE%"
if not exist "%PIP_CACHE_DIR%" mkdir "%PIP_CACHE_DIR%"
if not exist "%TEMP%" mkdir "%TEMP%"
if not exist "%XDG_CACHE_HOME%" mkdir "%XDG_CACHE_HOME%"
if not exist "%RAPIDOCR_MODEL_DIR%" mkdir "%RAPIDOCR_MODEL_DIR%"

echo ========================================
echo Install environment
echo Cache: %CACHE%
echo ========================================
echo.

where python >nul 2>&1
if errorlevel 1 (
  where py >nul 2>&1
  if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.10-3.13 with Add to PATH
    pause
    exit /b 1
  )
  set "PY=py -3"
) else (
  set "PY=python"
)

echo [1/3] Create .venv ...
if not exist "%ROOT%.venv\Scripts\python.exe" (
  %PY% -m venv "%ROOT%.venv"
  if errorlevel 1 (
    echo [ERROR] venv failed
    pause
    exit /b 1
  )
)

set "VENV_PY=%ROOT%.venv\Scripts\python.exe"
set "VENV_PIP=%ROOT%.venv\Scripts\pip.exe"

echo [2/3] Install Python packages ...
"%VENV_PY%" -m pip install --upgrade pip
"%VENV_PIP%" install -r "%ROOT%requirements.txt" --cache-dir "%PIP_CACHE_DIR%"
if errorlevel 1 (
  echo [ERROR] pip install failed. Try Python 3.10-3.13
  pause
  exit /b 1
)

echo [3/3] Download platform-tools ...
"%VENV_PY%" "%ROOT%setup_adb.py"
if errorlevel 1 (
  echo [WARN] ADB download failed. Put platform-tools here manually.
)

echo.
echo Done. Run start.bat or setup_wireless.bat next.
pause