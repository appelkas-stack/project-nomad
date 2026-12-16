@echo off
chcp 65001 >nul
title Erfenis-Radar
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

echo.
echo   Erfenis-Radar word begin...
echo.

where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)

%PY% --version >nul 2>nul
if errorlevel 1 (
  echo   Python is nog nie op hierdie rekenaar nie.
  echo   1. Gaan na https://www.python.org/downloads/ en laai Python af.
  echo   2. BELANGRIK: merk "Add python.exe to PATH" tydens installering.
  echo   3. Dubbelkliek dan weer op BEGIN_RADAR.
  echo.
  start https://www.python.org/downloads/
  pause
  exit /b 1
)

if exist ".git" (
  where git >nul 2>nul && git pull --ff-only >nul 2>nul && echo   Program opgedateer na die nuutste weergawe.
)

if not exist ".venv\Scripts\python.exe" (
  echo   Eerste keer: berei voor ^(een minuut^)...
  %PY% -m venv .venv
)
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
".venv\Scripts\python.exe" -m radar
pause
