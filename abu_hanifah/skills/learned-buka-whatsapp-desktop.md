# Skill Dipelajari: Buka WhatsApp Desktop (Bawa Tetingkap Sedia Ada Ke Hadapan)
- **Tarikh Direkod**: 2026-12-07T07:41:20+08:00
- **Sumber**: Abu Hanifah (voice session) + semakan proses live
- **Status**: DISAHKAN AKTIF (tetingkap WhatsApp berjaya dikenal pasti)
## 1. Maklumat Tetingkap WhatsApp Yang Sedang Aktif (Snapshot 2026-12-07 07:41)
| Perkara | Nilai |
| --- | --- |
| Proses (`ProcessName`) | `WhatsApp.Root` |
| PID semasa snapshot | `24300` (berubah setiap sesi) |
| MainWindowTitle | `WhatsApp` |
| MainWindowHandle (HWND) | `592496` (berubah setiap sesi) |
| Responding | `True` |
| Masa Mula | `12/07/2026 07:41:20` |
| Laluan Exe | `C:\Program Files\WindowsApps\5319275A.WhatsAppDesktop_2.2647.101.0_x64__cv1g1gvanyjgm\WhatsApp.Root.exe` |
### ✔️ Versi WhatsApp yang Dipasang
- **Versi Microsoft Store (utama)**: `2.2647.101.0` — `WhatsApp.Root.exe`
- **App Family**: `5319275A.WhatsAppDesktop_cv1g1gvanyjgm`
- **Launcher Store**: `shell:AppsFolder\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App`
- **Versi Desktop Lama (sisa/legacy)**: `C:\Users\mypc\AppData\Local\WhatsApp\WhatsApp.exe` v`2.2326.10`
- ⚠️ Ini punca mesej "(Outdated)" apabila dilancarkan melalui laluan exe ini.
- **KEUTAMAAN**: Sentiasa guna versi Microsoft Store dahulu.
## 2. Langkah Pelaksanaan (MESTI IKUT URUTAN)
### Langkah 1 — Semak tetingkap sedia ada
```powershell
$wa = Get-Process | Where-Object { $_.ProcessName -match 'WhatsApp' -and $_.MainWindowHandle -ne 0 }
```
- Jika `$wa` ada → **JANGAN buka tetingkap baharu**. Terus ke Langkah 2.
### Langkah 2 — Bawa tetingkap sedia ada ke hadapan
```powershell
Add-Type -AssemblyName Microsoft.VisualBasic
[Microsoft.VisualBasic.Interaction]::AppActivate($wa.Id)
```
- Nota: Elak `Add-Type -TypeDefinition`. Cukup `AppActivate` seperti skill Telegram.
### Langkah 3 — Jika WhatsApp belum berjalan, lancarkan versi Store
```powershell
$store = Get-AppxPackage -Name "*WhatsApp*" | Select-Object -First 1
Start-Process "shell:AppsFolder\$($store.PackageFamilyName)!App"
Start-Sleep -Seconds 8
```
### Langkah 4 — Sahkan
```powershell
Get-Process | Where-Object { $_.ProcessName -match 'WhatsApp' -and $_.MainWindowHandle -ne 0 } |
Select-Object Id, ProcessName, MainWindowTitle, Responding
```
- Berjaya jika `ProcessName = WhatsApp.Root`, `MainWindowTitle = WhatsApp`, `Responding = True`.
## 3. Perangkap Yang Dikenal Pasti (Avoid)
1. **JANGAN** guna `Start-Process "C:\Users\mypc\AppData\Local\WhatsApp\WhatsApp.exe"` — memunculkan tetingkap **"WhatsApp (Outdated)"** yang tidak berfungsi.
2. **JANGAN** lancarkan beberapa kali jika tetingkap sudah wujud — hanya fokuskan (AppActivate).
3. **Kod pepijat**: Jangan bina fungsi bantu bernama `Get-WaWindow` dengan `function` disusun rapat dalam blok panjang pada satu baris — ia boleh menyebabkan proses gagal/tidak dijalankan dengan betul. Gunakan satu-liner `Where-Object` terus.
4. `PowerShell` block mesti diguna sebagai `language="powershell"` penuh — bukan `powers` (tidak disokong).
## 4. Beza WhatsApp vs Project Lain
- **WhatsApp** → `Abu_Hanifah_Open_Interpreter` / skill ini (bawa tetingkap ke hadapan).
- **Threads** → `Abu_Hanifah_Automatic` (`main.py --post-now --variation 2`) — JANGAN keliru.
## 5. Rekod Kejayaan
- 2026-12-07 07:41 — Tetingkap WhatsApp Store (`WhatsApp.Root`, v2.2647.101.0) berjaya dikenal pasti, Responding=True, dan telah disimpan maklumatnya dalam fail skill ini.
