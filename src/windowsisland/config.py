"""User-facing configuration with on-disk persistence.

JSON file lives at:
  Windows: ``%APPDATA%/WindowsIsland/settings.json``
  Other:   ``~/.config/windowsisland/settings.json``

Pure Python — no Qt — so tests can run headless.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any


def default_config_dir() -> Path:
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "WindowsIsland"
    xdg = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(xdg) / "windowsisland"


@dataclass
class Settings:
    """All user-tunable settings, with sane defaults."""

    # Window placement
    monitor_index: int = 0
    top_offset: int = 8
    width_scale: float = 1.0

    # Behavior
    launch_on_startup: bool = False
    click_through_when_idle: bool = False
    pin_expanded_on_alert: bool = True
    notification_timeout_ms: int = 4000

    # Motion
    animation_speed: float = 1.0
    reduced_motion: bool = False

    # Audio
    sound_enabled: bool = True

    # Theme
    accent: str = "teal"

    # Provider
    provider: str = "demo"            # "demo" | "file" | "stdin"
    provider_path: str = ""

    # Shortcuts (string form parsed by Qt)
    shortcut_toggle_expanded: str = "Ctrl+Alt+I"
    shortcut_switch_focus: str = "Ctrl+Alt+Tab"

    schema_version: int = 1

    # ------------------------------------------------------------------ I/O
    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or (default_config_dir() / "settings.json")
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return cls()
        return cls.from_dict(data)

    def save(self, path: Path | None = None) -> Path:
        path = path or (default_config_dir() / "settings.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        os.replace(tmp, path)
        return path

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        known = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in data.items() if k in known}
        try:
            return cls(**filtered)
        except (TypeError, ValueError):
            return cls()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    # ------------------------------------------------------------------ derived
    def scaled_ms(self, ms: int) -> int:
        if self.reduced_motion:
            return max(1, int(ms * 0.25))
        speed = max(0.25, min(self.animation_speed, 3.0))
        return max(1, int(ms / speed))
