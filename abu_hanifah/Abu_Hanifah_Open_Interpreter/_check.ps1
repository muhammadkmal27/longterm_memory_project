
Get-WinEvent -LogName Application -MaxEvents 300 -ErrorAction SilentlyContinue |
  Where-Object { $_.Message -match 'notepad|chrome|brave' -or $_.ProviderName -match 'Application Error|AppCrash' } |
  Select-Object TimeCreated, Id, ProviderName, @{n='Msg';e={ ($_.Message -split "`n")[0] }} |
  Format-Table -AutoSize | Out-String -Width 300
