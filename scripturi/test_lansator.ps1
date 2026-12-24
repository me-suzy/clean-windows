# Porneste aplicatia prin Porneste.bat, verifica fereastra, apoi o inchide
$before = @(Get-Process pythonw -EA 0 | % Id)
Start-Process (Join-Path (Split-Path $PSScriptRoot) 'Porneste.bat')
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    $p = Get-Process pythonw -EA 0 | ? { $_.Id -notin $before -and $_.MainWindowTitle -eq 'Clean' }
    if ($p) { break }
}
$p | Select Id, MainWindowTitle, Responding
if ($p) { $null = $p.CloseMainWindow(); $p.WaitForExit(5000) }
