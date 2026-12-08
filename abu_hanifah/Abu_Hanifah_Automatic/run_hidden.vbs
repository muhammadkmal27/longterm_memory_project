' Launcher senyap untuk kempen Threads AI.
' Menjalankan MULA_KEMPEN_AI.bat tanpa memaparkan tetingkap konsol.
' Digunakan oleh Windows Task Scheduler: wscript.exe run_hidden.vbs

Dim sh, batPath, rc
Set sh = CreateObject("WScript.Shell")

batPath = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\")) & "MULA_KEMPEN_AI.bat"

' 0 = tetingkap tersembunyi, True = tunggu sehingga selesai
rc = sh.Run(Chr(34) & batPath & Chr(34), 0, True)

WScript.Quit rc
