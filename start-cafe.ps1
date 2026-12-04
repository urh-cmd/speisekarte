param(
  [string]$HostIp = "",
  [switch]$OpenBrowser
)

$ErrorActionPreference = "Stop"

function Get-LanIp {
  $candidates = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object {
      $_.IPAddress -notmatch "^127\." -and
      $_.IPAddress -notmatch "^169\.254\." -and
      $_.PrefixOrigin -ne "WellKnown"
    } |
    Sort-Object InterfaceMetric

  return ($candidates | Select-Object -First 1 -ExpandProperty IPAddress)
}

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

if (-not $HostIp) {
  $HostIp = Get-LanIp
}

Write-Host ""
Write-Host "Café Schmid Speisekarte"
Write-Host "Projekt: $projectRoot"
Write-Host "Lokal:   http://127.0.0.1:8753/"
if ($HostIp) {
  Write-Host "Im WLAN: http://$HostIp`:8753/"
  Write-Host "QR-Ziel: http://$HostIp`:8753/"
} else {
  Write-Host "Im WLAN: Bitte -HostIp angeben, z. B. 192.168.1.50"
}
Write-Host ""

if ($OpenBrowser) {
  Start-Process "http://127.0.0.1:8753/"
}

python serve.py
