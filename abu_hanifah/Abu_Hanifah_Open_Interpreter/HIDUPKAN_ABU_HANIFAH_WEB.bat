@echo off
chcp 65001 >nul
title Abu Hanifah Open Interpreter — Mod Chrome WebRTC Live
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [RALAT] Persekitaran maya Python ^(venv^) tidak dijumpai di folder ini.
    pause
    exit /b 1
)

".\venv\Scripts\python.exe" main.py --web %*
set "EXIT_CODE=%errorlevel%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo [AMARAN] Pelayan WebRTC berhenti dengan kod ralat %EXIT_CODE%.
) else (
    echo Sesi Chrome WebRTC Abu Hanifah selesai dengan selamat.
)

if "%~1"=="" pause
exit /b %EXIT_CODE%
