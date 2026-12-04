param(
  [string]$TargetDir = "$env:USERPROFILE\CafeSchmid\speisekarte",
  [string]$RepoUrl = "https://github.com/urh-cmd/speisekarte.git"
)

$ErrorActionPreference = "Stop"

function Require-Command($name, $wingetId) {
  if (Get-Command $name -ErrorAction SilentlyContinue) {
    Write-Host "$name vorhanden"
    return
  }
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "winget fehlt. Bitte $name manuell installieren."
  }
  Write-Host "$name fehlt, Installation startet..."
  winget install --id $wingetId --exact --accept-package-agreements --accept-source-agreements
  if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
    throw "$name konnte nicht installiert werden."
  }
}

Require-Command git "Git.Git"
Require-Command python "Python.Python.3.12"

if (-not (Test-Path $TargetDir)) {
  New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
}

if (-not (Test-Path (Join-Path $TargetDir ".git"))) {
  Write-Host "Repo wird geklont nach $TargetDir"
  git clone $RepoUrl $TargetDir
} else {
  Write-Host "Repo schon vorhanden, hole neuesten Stand..."
  git -C $TargetDir pull --ff-only
}

$startScript = Join-Path $TargetDir "start-cafe.ps1"
if (-not (Test-Path $startScript)) {
  throw "start-cafe.ps1 fehlt im Projekt."
}

Write-Host ""
Write-Host "Fertig."
Write-Host "Projekt: $TargetDir"
Write-Host "Starten mit:"
Write-Host "powershell -ExecutionPolicy Bypass -File `"$startScript`""
