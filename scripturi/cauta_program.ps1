# Cauta tot ce tine de un program: dezinstalator, foldere, servicii, sarcini, procese. Doar citeste.
# Exemplu: .\cauta_program.ps1 wondershare
param([Parameter(Mandatory)][string]$Nume)
$r = [regex]::Escape($Nume)
$k = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
     'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
     'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*'
'== Dezinstalatoare'
Get-ItemProperty $k -EA 0 | ? { "$($_.DisplayName) $($_.UninstallString) $($_.InstallLocation)" -match $r } |
    select DisplayName, InstallLocation, UninstallString | fl
'== Foldere'
'C:\Program Files', 'C:\Program Files (x86)', 'C:\Program Files (x86)\Common Files', 'D:\Program Files',
'D:\Program Files (x86)', $env:ProgramData, $env:LOCALAPPDATA, $env:APPDATA, 'C:\Users\Public\Documents' |
    % { Get-ChildItem $_ -Directory -Filter "*$Nume*" -EA 0 | % FullName }
'== Servicii'
Get-CimInstance Win32_Service | ? { $_.PathName -match $r } | select Name, State, PathName | fl
'== Sarcini programate'
Get-ScheduledTask | ? { "$($_.Actions.Execute)" -match $r } | select TaskName, State
'== Procese'
Get-Process | ? { $_.Path -match $r } | select Id, Name, Path | fl
