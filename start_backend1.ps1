# Starts Digi Vincent Backend 1 (local AI server) and shows the LAN IP for the phone.
# Usage:  .\start_backend1.ps1
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$Host.UI.RawUI.WindowTitle = 'Backend 1 - Digi Vincent'

# 1) Find a Python environment: .\venv, $env:BACKEND1_VENV, or the Mini Project 3 venv.
$candidates = @(
    (Join-Path $PSScriptRoot 'venv'),
    $env:BACKEND1_VENV,
    (Join-Path $PSScriptRoot '..\EE471-week4\venv')
) | Where-Object { $_ -and (Test-Path (Join-Path $_ 'Scripts\Activate.ps1')) }
if (-not $candidates) {
    Write-Host 'No virtual environment found. Create one with:' -ForegroundColor Red
    Write-Host '  python -m venv venv; .\venv\Scripts\pip install -r requirements.txt'
    exit 1
}
$venv = (Resolve-Path @($candidates)[0]).Path
. (Join-Path $venv 'Scripts\Activate.ps1')
Write-Host "Using venv: $venv"

# 2) Show the LAN IP (prefer 192.168.x.x, then other private ranges) of an active adapter.
$ips = Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' -and $_.AddressState -eq 'Preferred' } |
    Sort-Object { if ($_.IPAddress -like '192.168.*') { 0 } elseif ($_.IPAddress -like '10.*') { 1 } else { 2 } }
$ip = if ($ips) { @($ips)[0].IPAddress } else { 'UNKNOWN' }

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Yellow
Write-Host "  LAN IP:  $ip" -ForegroundColor Yellow
Write-Host "  PHONE URL (BACKEND 1):  HTTP://$($ip):5000" -ForegroundColor Yellow
if (@($ips).Count -gt 1) { Write-Host "  OTHER IPS: $((@($ips) | Select-Object -Skip 1 | ForEach-Object IPAddress) -join ', ')" -ForegroundColor DarkYellow }
Write-Host '==============================================================' -ForegroundColor Yellow
Write-Host ''
Write-Host 'Loading models (about 20-40 s)...'

# 3) Run the server (Ctrl+C to stop).
python -u app.py
