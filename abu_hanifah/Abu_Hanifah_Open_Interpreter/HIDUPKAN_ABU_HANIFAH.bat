@echo off
chcp 65001 >nul
title Abu Hanifah Open Interpreter (Pembantu Suara)
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [RALAT] Persekitaran maya Python ^(venv^) tidak dijumpai di folder ini.
    echo Sila rujuk README.md untuk memasang venv terlebih dahulu.
    pause
    exit /b 1
)

".\venv\Scripts\python.exe" main.py %*
set "EXIT_CODE=%errorlevel%"

echo.
if not "%EXIT_CODE%"=="0" (
    echo [AMARAN] Pembantu suara berhenti dengan kod ralat %EXIT_CODE%.
) else (
    echo Sesi Abu Hanifah selesai dengan selamat.
)

if "%~1"=="" pause
exit /b %EXIT_CODE%
