@echo off
rem Double-clickable shortcut: sets up the venv (if needed) and launches the app.
rem Pass --reset to recreate the venv, --dev for dev deps, --no-run for setup only.

setlocal
set "extra="
:parse
if "%~1"=="" goto run
if /I "%~1"=="--reset"  set "extra=%extra% -Reset"
if /I "%~1"=="--dev"    set "extra=%extra% -Dev"
if /I "%~1"=="--no-run" set "extra=%extra% -NoRun"
shift
goto parse
:run
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1" %extra%
