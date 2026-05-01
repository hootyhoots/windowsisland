"""Centralised colours, sizes, fonts.

All visual tokens live here so the rest of the UI never hard-codes a
colour or radius. Designed to feel like a Windows 11 mica/acrylic
overlay: deep charcoal background, subtle edge highlight, restrained
accent colours.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PyQt6.QtGui import QColor


@dataclass(frozen=True)
class AccentPalette:
    """Per-accent colour set."""
    active: QColor
    running: QColor
    waiting: QColor
    success: QColor
    error: QColor


ACCENTS: dict[str, AccentPalette] = {
    "teal": AccentPalette(
        active=QColor(64, 200, 220),
        running=QColor(64, 200, 220),
        waiting=QColor(255, 184, 76),
        success=QColor(72, 207, 144),
        error=QColor(244, 95, 95),
    ),
    "violet": AccentPalette(
        active=QColor(155, 130, 255),
        running=QColor(155, 130, 255),
        waiting=QColor(255, 184, 76),
        success=QColor(72, 207, 144),
        error=QColor(244, 95, 95),
    ),
    "blue": AccentPalette(
        active=QColor(96, 165, 250),
        running=QColor(96, 165, 250),
        waiting=QColor(255, 184, 76),
        success=QColor(72, 207, 144),
        error=QColor(244, 95, 95),
    ),
}


@dataclass(frozen=True)
class Theme:
    # Sizing
    idle_width: int = 220
    idle_height: int = 40
    expanded_width: int = 460
    expanded_height: int = 130
    approval_width: int = 520
    approval_height: int = 150
    notification_width: int = 360
    notification_height: int = 64

    # Animation durations (ms) — scaled by Settings.scaled_ms()
    expand_ms: int = 320
    collapse_ms: int = 260
    swap_ms: int = 220
    pulse_ms: int = 1400

    # Colours (independent of accent). default_factory because QColor is mutable.
    background: QColor = field(default_factory=lambda: QColor(14, 14, 16, 235))
    background_pressed: QColor = field(default_factory=lambda: QColor(22, 22, 26, 240))
    edge_highlight: QColor = field(default_factory=lambda: QColor(255, 255, 255, 28))
    text_primary: QColor = field(default_factory=lambda: QColor(245, 245, 248))
    text_secondary: QColor = field(default_factory=lambda: QColor(170, 172, 180))
    text_dim: QColor = field(default_factory=lambda: QColor(120, 122, 130))
    button_bg: QColor = field(default_factory=lambda: QColor(255, 255, 255, 18))
    button_bg_hover: QColor = field(default_factory=lambda: QColor(255, 255, 255, 30))
    button_bg_pressed: QColor = field(default_factory=lambda: QColor(255, 255, 255, 12))
    danger_bg: QColor = field(default_factory=lambda: QColor(244, 95, 95, 38))
    danger_bg_hover: QColor = field(default_factory=lambda: QColor(244, 95, 95, 60))
    accept_bg: QColor = field(default_factory=lambda: QColor(72, 207, 144, 38))
    accept_bg_hover: QColor = field(default_factory=lambda: QColor(72, 207, 144, 60))

    accent_name: str = "teal"

    @property
    def palette(self) -> AccentPalette:
        return ACCENTS.get(self.accent_name, ACCENTS["teal"])
