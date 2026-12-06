@echo off
chcp 65001 >nul
title Abu Hanifah Open Interpreter (Mod Teks)
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [RALAT] Persekitaran maya Python ^(venv^) tidak dijumpai di folder ini.
    pause
    exit /b 1
)

".\venv\Scripts\python.exe" main.py --text
set "EXIT_CODE=%errorlevel%"

echo.
pause
exit /b %EXIT_CODE%
