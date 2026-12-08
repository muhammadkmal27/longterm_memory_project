@echo off
chcp 65001 >nul
title Abu Hanifah AI Threads Campaign (DeepSeek)
cd /d "%~dp0"

rem Satu panggilan = satu post Threads.
rem Digunakan oleh Windows Task Scheduler (AbuHanifahThreadsAI) setiap jam.
rem Chrome berjalan headless (HEADLESS_MODE=True) - tidak kacau skrin.
rem Untuk lihat tetingkap Chrome:  python ai_campaign.py --show-browser
rem Untuk ujian tanpa pos:          python ai_campaign.py --dry-run --variation 3
rem Tukar variasi kempen dengan mengubah nilai --variation di bawah (1, 2 atau 3).

if not exist "logs" mkdir "logs"

python ai_campaign.py --variation 3 %* >> "logs\campaign_run.log" 2>&1
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo [AMARAN] Pusingan kempen AI gagal dengan kod %EXIT_CODE%. >> "logs\campaign_run.log"
)
exit /b %EXIT_CODE%
