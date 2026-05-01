<#
    Windows Island — one-command install + run.

    From a fresh Windows 11 prompt (you only need Python 3.11+):

        .\bootstrap.ps1

    What it does:
      1. Creates a private virtual environment in .venv\ (idempotent).
      2. Installs runtime dependencies.
      3. Launches the app.

    Re-running just launches the app — no reinstall unless requirements
    have changed.

    Flags:
      -Reset    Recreate the venv from scratch.
      -Dev      Also install dev dependencies (pytest, pyinstaller).
      -NoRun    Set up only; don't launch.
#>

[CmdletBinding()]
param(
    [switch]$Reset,
    [switch]$Dev,
    [switch]$NoRun
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoRoot

function Need-Python {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { return @("py", "-3.11") }
    $py = Get-Command python -ErrorAction SilentlyContinue
    if ($py) { return @("python") }
    Write-Host ""
    Write-Host "Python 3.11+ is required but was not found on PATH." -ForegroundColor Yellow
    Write-Host "Install it from https://www.python.org/downloads/windows/ and re-run."
    exit 1
}

$pythonCmd = Need-Python
$venvPath = Join-Path $repoRoot ".venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"

if ($Reset -and (Test-Path $venvPath)) {
    Write-Host "Removing existing virtual environment..."
    Remove-Item -Recurse -Force $venvPath
}

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment in .venv\ ..." -ForegroundColor Cyan
    & $pythonCmd[0] @($pythonCmd[1..($pythonCmd.Length - 1)]) -m venv $venvPath
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# Marker so we don't re-pip on every launch.
$reqHash = (Get-FileHash "$repoRoot\requirements.txt" -Algorithm SHA1).Hash
if ($Dev) {
    $reqHash += (Get-FileHash "$repoRoot\requirements-dev.txt" -Algorithm SHA1).Hash
}
$marker = Join-Path $venvPath ".req-hash"
$installed = (Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq $reqHash)

if (-not $installed) {
    Write-Host "Installing dependencies (one-time)..." -ForegroundColor Cyan
    & $venvPython -m pip install --upgrade pip --quiet
    & $venvPython -m pip install -r "$repoRoot\requirements.txt"
    if ($Dev) {
        & $venvPython -m pip install -r "$repoRoot\requirements-dev.txt"
    }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Set-Content -Path $marker -Value $reqHash
}

if ($NoRun) {
    Write-Host ""
    Write-Host "Setup complete. Launch with:  .\.venv\Scripts\python run.py" -ForegroundColor Green
    exit 0
}

Write-Host ""
Write-Host "Starting Windows Island..." -ForegroundColor Green
& $venvPython "$repoRoot\run.py" @args
