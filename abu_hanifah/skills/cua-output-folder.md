# Output CUA — Simpan Hanya Dalam Abu_Hanifah_Open_Interpreter

Skill ini memastikan semua output `cua-driver` yang dijalankan oleh Abu Hanifah Live tidak bertaburan
di workspace root atau folder projek lain.

## 🎙️ Pemicu

- Bila arahan melibatkan `cua-driver`, cua, kawalan aplikasi desktop natif, screenshot desktop, atau accessibility tree.

## 🔴 Peraturan Wajib

1. **Satu folder sahaja:** semua fail yang dihasilkan cua-driver —
   - screenshot PNG (`get_desktop_state` / `get_window_state` / `zoom` / `browser_*`)
   - state JSON, accessibility tree, log
   - script bantuan (cth `.cua_*.py` atau `bantuan.py`)
   **MESTI** disimpan dalam:
   ```
   C:\Users\mypc\Desktop\Longterm Memory Project\abu_hanifah\Abu_Hanifah_Open_Interpreter\cua\
   ```
2. **Guna laluan penuh** dalam arahan cua, contoh:
   ```powershell
   cua-driver call get_desktop_state '{"screenshot_out_file": "C:\\Users\\mypc\\Desktop\\Longterm Memory Project\\abu_hanifah\\Abu_Hanifah_Open_Interpreter\\cua\\skrin.png"}'
   ```
   ```powershell
   cua-driver call get_window_state '{"pid": 1234, "window_id": 456, "screenshot_out_file": "C:\\...\\Abu_Hanifah_Open_Interpreter\\cua\\window.png"}'
   ```
3. **DILARANG** menulis fail `.cua_*`, screenshot, dump, atau script cua di:
   - workspace root (`Longterm Memory Project\`)
   - folder projek lain (cth `Vocabulary\`)
   - Desktop, Documents, atau `%TEMP%`
4. Jika menggunakan arahan/script yang menulis fail relatif, tetapkan `WorkingDirectory` kepada
   `Abu_Hanifah_Open_Interpreter\cua\` (atau `Abu_Hanifah_Open_Interpreter`) supaya output kekal di dalam folder ini.
5. Jika perlu semak output, baca fail daripada folder `cua\` itu sahaja.

## Nota

- `open_interpreter_cli.run_cli_task()` sudah menjalankan CLI dengan `cwd = Abu_Hanifah_Open_Interpreter\`
  dan env `ABU_HANIFAH_CUA_DIR`.
- `main.py` memanggil `os.chdir(BASE_DIR)` di permulaan, jadi mod suara/WebRTC/teks bermula di folder ini.
- Folder `cua/` di-`.gitignore` — screenshot/state tidak di-commit ke git.
