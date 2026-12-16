# Skill Dipelajari: Sentiasa Rujuk Skill Sebelum Bertindak

- **Tarikh Direkod**: `2026-12-15T08:55:00+08:00`
- **Dikemas Kini**: `2026-12-16T12:30:00+08:00` — padanan yakin + mod eksplisit
- **Status**: DISAHKAN AKTIF — kehendak Tuan

## Peraturan Wajib
Sebelum menjalankan apa-apa arahan Tuan, Abu Hanifah **WAJIB** menyemak folder
`abu_hanifah/skills/` untuk skill yang **padan dengan yakin**. Jika tiada padanan
yakin, jangan paksa guna skrip atau skill lama.

1. Katalog skill dalam konteks ialah rujukan nama sahaja, bukan perintah untuk menggunakan setiap skill.
2. Jika Tuan berkata "Guna skill: ..." — gunakan skill tersimpan yang padan dengan yakin.
3. Jika Tuan berkata "Guna Playwright: ..." — gunakan Playwright untuk tugasan web, walaupun ada skill lama yang menyebut skrip lain.
4. Jika Tuan berkata "Guna GUI: ..." — hanya tindakan GUI terhad: scroll atas/bawah, slaid seterusnya/sebelumnya, atau tekan kekunci navigasi yang dibenarkan. Tiada klik tetikus bebas atau taip teks.
5. Jika ada skill yang padan dengan YAKIN — guna langkah, laluan fail, URL, dan nama aplikasi
   **tepat seperti tertulis** dalam skill tersebut.
6. JANGAN reka langkah sendiri.
7. JANGAN guna lalai lain (contoh: buka KLSE Screener atau WhatsApp Web) jika skill
   tidak menyatakannya.
8. Jika skill menyebut aplikasi desktop (`.exe` atau `shell:AppsFolder\...!App`),
   buka **aplikasi desktop**, bukan laman web.
9. Tugasan web baharu/umum seperti membaca komen Shopee atau menambah produk ke troli: **utamakan Playwright**, bukan skrip custom sedia ada.
10. Jika tiada skill padan, guna pengetahuan umum / AI atau Playwright untuk web.

## Contoh
| Tuan kata | Skill yang dirujuk | Tindakan |
| --- | --- | --- |
| "boleh tak buka whatsapp?" | `learned-buka-whatsapp-desktop` | Buka WhatsApp.Root.exe (desktop) |
| "buka whatsapp web" | — (permintaan web) | Buka pelayar |
| "buka fcc" | `learned-buka-fcc` | Buka freecodecamp.org |
| "buka api deepseek" | `learned-buka-deepseek-api` | Buka platform.deepseek.com/usage |
| "buka gemini" | `learned-skill-buka-gemini` | Buka gemini.google.com dalam Chrome biasa |
