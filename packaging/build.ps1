<#
    Build Windows Island into a .exe.

    Usage (from a clean Windows 11 prompt):

        py -3.11 -m venv .venv
        .\.venv\Scripts\activate
        pip install -r requirements-dev.txt
        .\packaging\build.ps1

    Result:
        dist\WindowsIsland\WindowsIsland.exe   (folder build, faster startup)

    Pass -OneFile to bundle into a single self-extracting .exe.
#>

[CmdletBinding()]
param(
    [switch]$OneFile,
    [switch]$Clean,
    [switch]$Installer
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path "$PSScriptRoot\.."
Set-Location $repoRoot

if ($Clean) {
    Write-Host "Cleaning build/ and dist/..."
    Remove-Item -Recurse -Force "$repoRoot\build" -ErrorAction SilentlyContinue
    Remove-Item -Recurse -Force "$repoRoot\dist" -ErrorAction SilentlyContinue
}

# Make sure pyinstaller is available.
$pyinstaller = Get-Command pyinstaller -ErrorAction SilentlyContinue
if (-not $pyinstaller) {
    Write-Error "pyinstaller is not on PATH. Did you run 'pip install -r requirements-dev.txt' inside an activated venv?"
}

$specPath = "$repoRoot\packaging\windowsisland.spec"

$args = @($specPath, "--noconfirm")
if ($OneFile) {
    # When -OneFile is requested, bypass the spec and use the CLI form so we
    # get a true single-file .exe. The spec is for the (preferred) folder build.
    $args = @(
        "--noconfirm",
        "--onefile",
        "--name", "WindowsIsland",
        "--windowed",
        "--collect-all", "PyQt6",
        "--paths", "$repoRoot\src",
        "$repoRoot\run.py"
    )
    $iconPath = "$repoRoot\assets\windowsisland.ico"
    if (Test-Path $iconPath) {
        $args += @("--icon", $iconPath)
    }
}

Write-Host "Running: pyinstaller $($args -join ' ')"
& pyinstaller @args

if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller failed (exit $LASTEXITCODE)"
}

if ($OneFile) {
    $out = "$repoRoot\dist\WindowsIsland.exe"
} else {
    $out = "$repoRoot\dist\WindowsIsland\WindowsIsland.exe"
}

if (Test-Path $out) {
    $size = (Get-Item $out).Length / 1MB
    Write-Host ""
    Write-Host "Built: $out  ($([math]::Round($size, 1)) MB)" -ForegroundColor Green
    Write-Host "Run it directly, or zip the dist\WindowsIsland\ folder for distribution."
} else {
    Write-Error "Build appeared to succeed but $out is missing."
}

if ($Installer) {
    if ($OneFile) {
        Write-Warning "Installer wraps the folder build, not the single-file .exe. Skipping."
        return
    }
    $makensis = Get-Command makensis -ErrorAction SilentlyContinue
    if (-not $makensis) {
        Write-Warning ""
        Write-Warning "makensis not found on PATH — skipping installer build."
        Write-Warning "Install NSIS from https://nsis.sourceforge.io/, then re-run with -Installer."
        return
    }
    Write-Host ""
    Write-Host "Building installer with NSIS..." -ForegroundColor Cyan
    & makensis -V2 "$repoRoot\packaging\installer.nsi"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "makensis failed (exit $LASTEXITCODE)"
    }
    $setup = "$repoRoot\WindowsIsland-Setup.exe"
    if (Test-Path $setup) {
        $setupSize = (Get-Item $setup).Length / 1MB
        Write-Host "Installer: $setup  ($([math]::Round($setupSize, 1)) MB)" -ForegroundColor Green
    }
}
