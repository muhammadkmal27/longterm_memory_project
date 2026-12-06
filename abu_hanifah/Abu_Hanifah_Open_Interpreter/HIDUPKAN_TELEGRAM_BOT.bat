@echo off
chcp 65001 >nul
title Abu Hanifah Telegram Remote Bridge
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo [RALAT] venv tidak dijumpai.
    pause
    exit /b 1
)

".\venv\Scripts\python.exe" main.py --telegram %*
set "EXIT_CODE=%errorlevel%"
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
