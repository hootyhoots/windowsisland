"""User-facing configuration with on-disk persistence.

Settings are stored as JSON in a per-user config directory:
  Windows: %APPDATA%/WindowsIsland/settings.json
  Other:   ~/.config/windowsisland/settings.json

The config layer is intentionally pure-Python (no Qt) so tests don't need
a display.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any
import json
import os
import sys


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
    monitor_index: int = 0          # which screen the island lives on
    top_offset: int = 8             # px below the top edge of that monitor
    width_scale: float = 1.0        # multiplier on the idle pill width

    # Behavior
    launch_on_startup: bool = False
    click_through_when_idle: bool = False
    pin_on_approval: bool = True
    notification_timeout_ms: int = 4000
    success_timeout_ms: int = 2500
    compact_mode: bool = False

    # Motion
    animation_speed: float = 1.0    # 1.0 = default, <1 slower, >1 faster
    reduced_motion: bool = False

    # Audio
    sound_enabled: bool = True

    # Theme
    accent: str = "teal"            # see ui.theme.ACCENTS

    # Provider
    provider: str = "mock"          # "mock" | "file" | "stdin"
    provider_path: str = ""         # path used by file provider

    # Shortcuts (string form parsed by Qt)
    shortcut_toggle_expanded: str = "Ctrl+Alt+I"
    shortcut_approve: str = "Ctrl+Alt+Y"
    shortcut_deny: str = "Ctrl+Alt+N"

    # Hidden / advanced
    schema_version: int = 1

    # ------------------------------------------------------------------ I/O
    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        """Load settings, returning defaults if file missing or invalid."""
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
        # Atomic write so a crash mid-save doesn't truncate the file.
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
        """Apply animation speed + reduced-motion to a duration."""
        if self.reduced_motion:
            return max(1, int(ms * 0.25))
        speed = max(0.25, min(self.animation_speed, 3.0))
        return max(1, int(ms / speed))
