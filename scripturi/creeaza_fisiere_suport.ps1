# Creeaza (sau rescrie) requirements.txt, Porneste.bat si pytest.ini
$d = Split-Path $PSScriptRoot
[IO.File]::WriteAllText("$d\requirements.txt", "PyQt5>=5.15`npsutil>=5.9`n")
[IO.File]::WriteAllText("$d\Porneste.bat", "@echo off`r`ncd /d `"%~dp0`"`r`nstart `"`" pythonw main.py`r`n")
[IO.File]::WriteAllText("$d\pytest.ini", "[pytest]`npythonpath = .`ntestpaths = tests`naddopts = -p no:dash`n")
