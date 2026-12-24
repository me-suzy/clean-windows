# Ruleaza testele automate
Push-Location (Split-Path $PSScriptRoot)
python -m pytest -q --tb=short
Pop-Location
