# Skill Dipelajari: Buka Chrome Biasa (Bukan Playwright)

- **Tarikh Direkod Asal**: `2026-12-06T09:49:19+08:00`
- **Dipindah dari**: `abu_hanifah/kemahiran/` (folder lama yang tidak dibaca sistem)
- **Status**: DISAHKAN AKTIF

## Bila skill ini digunakan
Apabila Tuan berkata **"browser biasa"**, **"chrome biasa"**, **"bukan playwright"**, atau **"tanpa playwright"**.

## Langkah
1. Gunakan Google Chrome biasa — **jangan** guna profil Playwright (`browser_profile`).
2. Laluan Chrome: `C:\Program Files\Google\Chrome\Application\chrome.exe`
3. Dalam PowerShell: `Start-Process "C:\Program Files\Google\Chrome\Application\chrome.exe" "<URL>"`
4. Chrome biasa penting untuk laman AI/video (Gemini, Claude, ChatGPT, YouTube) kerana
   ia menggunakan profil peribadi Tuan, bukan profil automasi.

## Nota
Kod Abu Hanifah kini mengendalikan ini secara automatik melalui `open_in_plain_chrome()`,
jadi skill ini berfungsi sebagai rujukan sahaja.
