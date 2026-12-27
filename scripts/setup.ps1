# Creates the Python environment. Run from the project folder.
param([string]$Venv = ".venv", [switch]$Dev)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$found = & py -3.12 -c "import sys; print(sys.version_info[:2] == (3, 12))"
if ($found -ne "True") { throw "Python 3.12 is needed. Install it from python.org, then try again." }
if (-not [IO.Path]::IsPathRooted($Venv)) { $Venv = Join-Path $root $Venv }
if ($Venv.Length -gt 120) { throw "This folder path is too long for Windows. Move the project to a short path such as C:\b7, or pass -Venv C:\b7env" }
& py -3.12 -m venv $Venv
if ($LASTEXITCODE) { throw "Could not create the environment." }
$from = @()
$wheels = Join-Path $root "wheels"
if (Test-Path $wheels) { $from = @("--no-index", "--find-links", $wheels) }  # no internet needed
$list = if ($Dev) { "requirements-dev.txt" } else { "requirements.txt" }
& "$Venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-deps -q @from -r (Join-Path $root "requirements.txt")
if ($LASTEXITCODE) { throw "Installation failed. Check the internet connection." }
if ($Dev) {
    & "$Venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r (Join-Path $root $list)
    if ($LASTEXITCODE) { throw "Installation failed. Check the internet connection." }
}
& "$Venv\Scripts\python.exe" -m pip check
if ($LASTEXITCODE) { throw "The installed packages do not fit together." }
Write-Output "Ready. Python: $Venv\Scripts\python.exe"
