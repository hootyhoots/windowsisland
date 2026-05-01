# PyInstaller spec for Windows Island.
#
# Build:
#   pyinstaller packaging/windowsisland.spec
#
# Produces:
#   dist/WindowsIsland/WindowsIsland.exe  (folder build, faster startup)
#
# For a single-file .exe pass --onefile to PyInstaller via build.ps1, or
# flip the EXE/COLLECT block at the bottom.
#
# Spec is platform-aware: on Windows we suppress the console window;
# elsewhere we leave it on for dev sanity.

# noqa: F821 — `Analysis`, `PYZ`, `EXE`, `COLLECT` are injected by PyInstaller.

import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(os.path.abspath(os.path.dirname(SPEC))).parent  # noqa: F821 - SPEC injected by PyInstaller
SRC = ROOT / "src"
ENTRY = ROOT / "run.py"

# Make sure PyInstaller can resolve our package even though it lives in src/.
sys.path.insert(0, str(SRC))


hidden = []
hidden += collect_submodules("windowsisland")
hidden += collect_submodules("PyQt6")

# We don't ship a real icon yet — fall back to no-icon if missing so
# the build doesn't fail on a fresh checkout.
icon_path = ROOT / "assets" / "windowsisland.ico"
icon = str(icon_path) if icon_path.exists() else None


a = Analysis(
    [str(ENTRY)],
    pathex=[str(SRC)],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # PyInstaller pulls these in transitively but they're heavy and
    # unused; explicit excludes keep the .exe smaller.
    excludes=["tkinter", "test", "unittest"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

is_windows = sys.platform.startswith("win")

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="WindowsIsland",
    debug=False,
    strip=False,
    upx=False,
    console=not is_windows,    # hide console only on the final platform
    disable_windowed_traceback=False,
    icon=icon,
    contents_directory=".",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="WindowsIsland",
)
