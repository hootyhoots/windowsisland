@echo off
rem One-shot build: assumes you've already created and activated a venv
rem and run `pip install -r requirements-dev.txt`.
rem
rem Pass --onefile to produce a single-file .exe instead of a folder build.

pushd "%~dp0\.."
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build.ps1" %*
set EXIT=%ERRORLEVEL%
popd
exit /b %EXIT%
