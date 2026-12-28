@echo off
chcp 65001 >nul
title Abu Hanifah Fasa 8 - AI-Assisted QA & Visual Audit
cd /d "%~dp0"

rem ============================================================
rem  ABU HANIFAH FASA 8 - AI-Assisted QA & Visual Audit
rem  Playwright + AI visual check dalam Docker (production-like), READ-ONLY.
rem  Laporan: ai_assisted_qa.md di root projek sasaran.
rem
rem  Contoh:
rem    MULA_FASA8.bat --project "C:\path\ke\projek"
rem    MULA_FASA8.bat --project "C:\path\ke\projek" --max-pages 25
rem    MULA_FASA8.bat --project "C:\path\ke\projek" --roles guest,free,paid
rem    MULA_FASA8.bat --project "C:\path\ke\projek" --no-ai
rem ============================================================

if "%~1"=="" (
    echo [i] Tiada --project diberi. Cuba guna QA_PROJECT dalam .env atau folder semasa.
    echo [i] Contoh: MULA_FASA8.bat --project "C:\path\ke\projek"
)

python qa_audit.py %*
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo [AMARAN] Fasa 8 tamat dengan kod %EXIT_CODE%.
)
pause
exit /b %EXIT_CODE%
