@echo off
chcp 65001 >nul
title Abu Hanifah Threads 2.0 - Auto-Like AI (DeepSeek)
cd /d "%~dp0"

rem ============================================================
rem  KEMPEN THREADS 2.0 - FASA 1: AUTO-LIKE (AI + semakan Malaysia)
rem  Carian & like berjalan di Chrome headless (tidak kacau skrin).
rem
rem  Untuk ujian tanpa like:  python engagement_campaign.py --dry-run
rem  Untuk pusingan biasa:    python engagement_campaign.py --live --max-likes 2
rem  Sebanyak mungkin like:   python engagement_campaign.py --live --max-likes 0 --queries-per-run 999
rem  Sejarah like:            python engagement_campaign.py --history
rem  Berjalan berterusan:     python engagement_campaign.py --live --loop --interval-minutes 90
rem
rem  Laluan jadual ini: --max-likes 0 (tanpa had) + --queries-per-run 999 (semua query)
rem ============================================================

if not exist "logs" mkdir "logs"

python engagement_campaign.py --live --max-likes 0 --queries-per-run 999 %* >> "logs\engagement_run.log" 2>&1
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo [AMARAN] Pusingan auto-like gagal dengan kod %EXIT_CODE%. >> "logs\engagement_run.log"
)
exit /b %EXIT_CODE%
