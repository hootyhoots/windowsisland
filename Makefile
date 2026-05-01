# Convenience wrappers around the most common dev commands.
# Usage examples:
#   make run          # set up venv (idempotent) and launch the app
#   make test         # run the unit test suite
#   make exe          # build dist/WindowsIsland/ via PyInstaller (host OS)
#   make exe-onefile  # single-file build
#   make installer    # NSIS installer (requires makensis)
#   make clean        # remove build/, dist/, .venv/

PYTHON ?= python3
VENV   := .venv
VPY    := $(VENV)/bin/python
ifeq ($(OS),Windows_NT)
  VPY := $(VENV)/Scripts/python
endif

.PHONY: help run dev test exe exe-onefile installer clean reset bootstrap

help:
	@echo "make run            install (if needed) + launch"
	@echo "make dev            install dev dependencies into the venv"
	@echo "make test           run the unit tests"
	@echo "make exe            build a folder distribution via PyInstaller"
	@echo "make exe-onefile    build a single-file binary"
	@echo "make installer      build the Windows installer (NSIS required)"
	@echo "make clean          remove build/, dist/, .venv/"

bootstrap $(VPY):
	@bash bootstrap.sh --no-run

run: $(VPY)
	$(VPY) run.py

dev: $(VPY)
	$(VPY) -m pip install -r requirements-dev.txt

test: dev
	$(VPY) -m pytest

exe: dev
	$(VPY) -m PyInstaller --noconfirm packaging/windowsisland.spec

exe-onefile: dev
	$(VPY) -m PyInstaller --noconfirm --onefile --name WindowsIsland \
	    --windowed --collect-all PyQt6 --paths src run.py

installer: exe
	@command -v makensis >/dev/null 2>&1 || { \
	    echo "makensis is not on PATH. Install NSIS from https://nsis.sourceforge.io/"; \
	    exit 1; \
	}
	makensis -V2 packaging/installer.nsi

clean:
	rm -rf build dist .venv .pytest_cache *.egg-info
