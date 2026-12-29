# Opened by the BaySense shortcut on the desktop. Starts the website and opens it in the browser.
$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "BaySense"
$folder = "C:\b7\baysense-bbcf2a44292a"
$python = Join-Path $folder ".venv\Scripts\python.exe"
$site = "http://127.0.0.1:8000"

function Test-Site {
    try { return (Invoke-WebRequest "$site/readyz" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { return $false }
}

try {
    if (Test-Site) {
        Write-Output "BaySense is already running. Opening it in the browser."
        Start-Process $site
        Start-Sleep -Seconds 3
        exit 0
    }
    Set-Location $folder
    # On another Wi-Fi or hotspot the laptop gets a new address. The phone command asks before it saves.
    $changed = & $python -c "from pathlib import Path; from urllib.parse import urlsplit; from parking.config import load_config; from parking.network import wifi_addresses; h = wifi_addresses(); u = urlsplit(load_config(Path('config.toml')).public_base_url).hostname; print('yes' if h and u != h[0] else 'no')"
    if ($changed -eq "yes") {
        Write-Output "The Wi-Fi address of this laptop has changed, so the phone link must change too."
        & $python -m parking phone
    }
    Write-Output ""
    Write-Output "Starting BaySense. Keep this window open. To stop, press Ctrl+C or close it."
    Write-Output ""
    # Opens the browser as soon as the website answers.
    $wait = "foreach (`$i in 1..60) { try { if ((Invoke-WebRequest '$site/readyz' -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) { Start-Process '$site'; break } } catch { }; Start-Sleep -Milliseconds 500 }"
    Start-Process powershell -WindowStyle Hidden -ArgumentList "-NoProfile", "-Command", "`"$wait`""
    & (Join-Path $folder "scripts\start.ps1")
} catch {
    Write-Output ""
    Write-Output "BaySense could not start: $($_.Exception.Message)"
    Read-Host "Press Enter to close"
    exit 1
}
