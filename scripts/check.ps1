# Style checks and all tests. Stops with an error if anything fails.
param([string]$Python = ".venv\Scripts\python.exe")
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    & $Python -m ruff check .; $a = $LASTEXITCODE
    & $Python -m ruff format --check .; $b = $LASTEXITCODE
    & $Python -m pytest; $c = $LASTEXITCODE
} finally { Pop-Location }
if ($a -or $b -or $c) { Write-Output "FAILED: ruff $a, format $b, tests $c"; exit 1 }
Write-Output "ALL CHECKS PASSED"
