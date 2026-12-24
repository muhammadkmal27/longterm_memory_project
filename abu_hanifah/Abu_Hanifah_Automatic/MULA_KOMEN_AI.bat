@echo off
chcp 65001 >nul
title Abu Hanifah Threads 2.0 - Auto-Komen (Copywriting)
cd /d "%~dp0"

rem ============================================================
rem  KEMPEN THREADS 2.0 - FASA 2: AUTO-KOMEN (selepas like)
rem  Komen copywriting tetap pada setiap post yang telah di-like.
rem  Jarak rawak 4-10 minit, maks 3 komen/pusingan, tiada had harian.
rem
rem  Untuk ujian tanpa komen: python engagement_comment.py --dry-run
rem  Untuk pusingan biasa:    python engagement_comment.py --live --max-comments 3
rem  Status ringkas:          python engagement_comment.py --status
rem  Sejarah like -> komen:   python engagement_comment.py --history
rem ============================================================

if not exist "logs" mkdir "logs"

python engagement_comment.py --live --max-comments 3 %* >> "logs\comment_run.log" 2>&1
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo [AMARAN] Pusingan auto-komen gagal dengan kod %EXIT_CODE%. >> "logs\comment_run.log"
)
exit /b %EXIT_CODE%
