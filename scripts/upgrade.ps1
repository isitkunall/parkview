# Moves settings, bookings and results from an older version to this one.
# Unpack the new version beside the old one, then run this from the new folder:
#   scripts\upgrade.ps1 -Old C:\b7\OLD_FOLDER
# The old folder is only read, except for one new backup inside its data folder.
param([Parameter(Mandatory = $true)][string]$Old, [string]$Python = ".venv\Scripts\python.exe")
$ErrorActionPreference = "Stop"
$new = Split-Path $PSScriptRoot -Parent
$Old = (Resolve-Path -LiteralPath $Old).Path
$oldPython = Join-Path $Old ".venv\Scripts\python.exe"
$started = $false
Push-Location $new
try {
    if ($Old.TrimEnd("\") -eq $new.TrimEnd("\")) { throw "Give the folder of the OLD version." }
    foreach ($need in "config.toml", "parking\__main__.py", ".venv\Scripts\python.exe") {
        if (-not (Test-Path -LiteralPath (Join-Path $Old $need))) { throw "This is not an installed old version. Missing: $need" }
    }
    foreach ($mine in "config.toml", "data") {
        if (Test-Path -LiteralPath (Join-Path $new $mine)) { throw "This version already has '$mine'. Nothing was changed." }
    }

    # A full path would make both versions use one database.
    $folder = & $oldPython -c "import sys, tomllib; print(tomllib.load(open(sys.argv[1], 'rb')).get('data_dir', 'data'))" (Join-Path $Old "config.toml")
    if ($LASTEXITCODE) { throw "Could not read the old settings." }
    if ([IO.Path]::IsPathRooted($folder) -or $folder -ne "data") { throw "The old settings use another data folder ($folder). Follow 'By hand' in docs\manual.md, section 5." }

    Push-Location $Old
    try {
        $address = & $oldPython -c "import sys; from pathlib import Path; from parking.config import address; sys.exit(address(Path(sys.argv[1])))" config.toml
        if ($LASTEXITCODE) { throw "$address" }
        $running = $false
        try { $running = (Invoke-WebRequest "$address/healthz" -UseBasicParsing -TimeoutSec 3).StatusCode -eq 200 } catch { }
        if ($running) { throw "The old version is running. Press Ctrl+C in its window, then try again. Nothing was changed." }
        Write-Output "1. Making a backup of the old version"
        $said = & $oldPython -m parking backup --config config.toml
        if ($LASTEXITCODE) { throw "The backup failed. Nothing was changed." }
    } finally { Pop-Location }
    $made = "$($said | Where-Object { $_ -like 'Backup saved: *' })" -replace "^Backup saved: ", ""
    if (-not $made) { throw "The backup folder was not reported." }
    if (-not [IO.Path]::IsPathRooted($made)) { $made = Join-Path $Old $made }

    if (-not (Test-Path $Python)) {
        Write-Output "2. Installing this version"
        & powershell -NoProfile -ExecutionPolicy Bypass -File scripts\setup.ps1
        if ($LASTEXITCODE) { throw "The installation failed." }
    }
    Write-Output "3. Copying settings and data"
    $started = $true
    Copy-Item -LiteralPath (Join-Path $Old "config.toml") -Destination "config.toml"
    & $Python -m parking restore $made
    if ($LASTEXITCODE) { throw "The data could not be copied." }
    Write-Output "4. Updating the database"
    & $Python -m parking migrate
    if ($LASTEXITCODE) { throw "The database could not be updated." }
    Write-Output "DONE. Start with scripts\start.ps1. Your passphrase is the same."
    Write-Output "To go back, close this version and start the old folder again: $Old"
} catch {
    if ($started) {  # both were made by this run: the check above found neither
        Remove-Item "config.toml" -Force -ErrorAction SilentlyContinue
        Remove-Item "data" -Recurse -Force -ErrorAction SilentlyContinue
    }
    Write-Output "STOPPED: $($_.Exception.Message)"
    Write-Output "The old version still works as before."
    exit 1
} finally { Pop-Location }
