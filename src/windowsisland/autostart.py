"""Cross-platform "launch on startup" support.

On Windows: writes/removes a value under
``HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run``. The value's
data is the absolute command line that launches the app — either the
packaged ``.exe`` if we're frozen, or ``python run.py`` if we're
running from source.

On other platforms it's a no-op so callers can use it unconditionally.
"""

from __future__ import annotations

import logging
import os
import shlex
import sys
from pathlib import Path

log = logging.getLogger(__name__)

REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
REG_VALUE_NAME = "WindowsIsland"


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def _command_line() -> str:
    """Return the command Windows should run on login."""
    if _is_frozen():
        # Quote in case the path contains spaces.
        return f'"{sys.executable}"'
    # Source build: invoke the venv's python on run.py.
    py = sys.executable
    script = str(Path(__file__).resolve().parents[2] / "run.py")
    if sys.platform.startswith("win"):
        return f'"{py}" "{script}"'
    return shlex.join([py, script])


def is_enabled() -> bool:
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg  # type: ignore
    except ImportError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as key:
            value, _ = winreg.QueryValueEx(key, REG_VALUE_NAME)
            return bool(value)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_enabled(enabled: bool) -> bool:
    """Returns True if the registry was actually changed (or was already correct)."""
    if not sys.platform.startswith("win"):
        # Honest no-op rather than silent failure.
        log.info("autostart: ignored on non-Windows platform")
        return False
    try:
        import winreg  # type: ignore
    except ImportError:
        return False
    try:
        # Always create-or-open so writes work on a fresh user profile.
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_KEY, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, REG_VALUE_NAME, 0, winreg.REG_SZ,
                                  _command_line())
            else:
                try:
                    winreg.DeleteValue(key, REG_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        log.exception("autostart: registry update failed")
        return False
