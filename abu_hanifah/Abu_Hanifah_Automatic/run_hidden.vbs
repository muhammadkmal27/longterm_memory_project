' Launcher senyap untuk kempen Threads AI.
' Menjalankan MULA_KEMPEN_AI.bat (atau .bat lain diberi sebagai argumen) tanpa
' memaparkan tetingkap konsol.
' Digunakan oleh Windows Task Scheduler:
'   wscript.exe run_hidden.vbs                      -> MULA_KEMPEN_AI.bat (posting 1.0)
'   wscript.exe run_hidden.vbs MULA_LIKE_AI.bat     -> MULA_LIKE_AI.bat (auto-like 2.0)

Dim sh, batPath, rc, batName, dirPath
Set sh = CreateObject("WScript.Shell")

dirPath = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
batName = "MULA_KEMPEN_AI.bat"
If WScript.Arguments.Count > 0 Then
    If WScript.Arguments(0) <> "" Then batName = WScript.Arguments(0)
End If
batPath = dirPath & batName

' 0 = tetingkap tersembunyi, True = tunggu sehingga selesai
rc = sh.Run(Chr(34) & batPath & Chr(34), 0, True)

WScript.Quit rc
