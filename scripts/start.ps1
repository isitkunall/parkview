# Starts the image checker and the web service together. Ctrl+C stops both.
param([string]$Config = "config.toml", [string]$Python = ".venv\Scripts\python.exe")
$ErrorActionPreference = "Stop"
Push-Location (Split-Path $PSScriptRoot -Parent)
$started = @()
try {
    if (-not (Test-Path $Python)) { throw "Run scripts\setup.ps1 first." }
    $address = & $Python -c "import sys; from pathlib import Path; from parking.config import address; sys.exit(address(Path(sys.argv[1])))" $Config
    if ($LASTEXITCODE) { throw "$address" }
    foreach ($part in "worker", "serve") {
        $started += Start-Process $Python -ArgumentList "-m", "parking", $part, "--config", "`"$Config`"" -NoNewWindow -PassThru
    }
    $ready = $false
    foreach ($try in 1..40) {
        try { $ready = (Invoke-WebRequest "$address/readyz" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { }
        if ($ready -or $started[1].HasExited) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) { throw "The service did not start. Read the message above." }
    Write-Output "READY  $address/operator"
    while (-not ($started | Where-Object HasExited)) { Start-Sleep -Milliseconds 500 }
    Write-Output "One part stopped, so the other is stopped too."
} finally {
    foreach ($one in $started) { if (-not $one.HasExited) { Stop-Process -Id $one.Id -Force } }
    Pop-Location
}
