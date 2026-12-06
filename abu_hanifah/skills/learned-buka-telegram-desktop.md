# Skill Dipelajari: Buka Telegram Desktop

- Tarikh Direkod: 2026-12-06

## Laluan
- Exe: C:\Users\mypc\AppData\Roaming\Telegram Desktop\Telegram.exe
- AppID: Telegram.TelegramDesktop

## Cara Berjaya
1. Semak proses: Get-Process Telegram
2. Jika tiada, Start-Process laluan exe di atas
3. Jika sudah berjalan, bawa ke hadapan: Add-Type -AssemblyName Microsoft.VisualBasic lalu [Microsoft.VisualBasic.Interaction]::AppActivate(ID)
4. Sahkan: Get-Process Telegram (Id, MainWindowTitle, Responding)

NOTA: Elak Add-Type -TypeDefinition, guna AppActivate.

