@echo off
title Abu Hanifah Saham - Pemantauan Pagi
echo ========================================================
echo       ABU HANIFAH SAHAM: ENJIN PEMANTAUAN AKTIF
echo  Mengesan Kaunter Sentuh Mid/Lower BB Weekly & Monthly
echo ========================================================
echo.
cd /d "%~dp0"
python main.py --monitor
pause
