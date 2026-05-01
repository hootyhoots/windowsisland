"""Media (music / podcast) renderer.

Compact: tiny dot + scrolling title.
Expanded: title, artist, source, progress bar, transport controls.
"""

from __future__ import annotations

from PyQt6.QtCore import QPropertyAnimation, QSize, Qt, pyqtProperty
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..theme import Theme
from .base import ActivityRenderer, hms, label


class MediaRenderer(ActivityRenderer):
    compact_size = QSize(280, 40)
    expanded_size = QSize(440, 140)

    def accent(self):
        return self.theme.palette.active

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 6, 14, 6)
        h.setSpacing(10)
        h.addWidget(_PlayingDot(self.theme, self.activity.data.get("playing", True)))
        title = self.activity.title or "Now playing"
        artist = self.activity.data.get("artist", "")
        text = f"{title}" if not artist else f"{title} · {artist}"
        h.addWidget(label(text, color=QColor(self.theme.text_primary),
                          size=12, weight=600), 1)
        return w

    def build_expanded(self, parent=None):
        return _MediaExpanded(self.activity, self.theme, parent=parent)


class _PlayingDot(QWidget):
    """Three small bars that animate when playing."""

    def __init__(self, theme: Theme, playing: bool, parent=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._playing = playing
        self._phase: float = 0.0
        self.setFixedSize(18, 18)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        if playing:
            anim = QPropertyAnimation(self, b"phase", self)
            anim.setDuration(900)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setLoopCount(-1)
            anim.start()
            self._anim = anim

    def get_phase(self) -> float:
        return self._phase

    def set_phase(self, v: float) -> None:
        self._phase = float(v)
        self.update()

    phase = pyqtProperty(float, fget=get_phase, fset=set_phase)

    def paintEvent(self, event):  # noqa: N802
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        accent = self._theme.palette.active
        for i in range(3):
            phase = (self._phase + i * 0.33) * math.tau
            h = 6 + (4 if self._playing else 0) * (0.5 + 0.5 * math.sin(phase))
            x = 2 + i * 5
            y = (self.height() - h) / 2
            p.setBrush(accent)
            p.drawRoundedRect(int(x), int(y), 3, int(h), 1.5, 1.5)


class _MediaExpanded(QWidget):
    def __init__(self, activity, theme, parent=None) -> None:
        super().__init__(parent)
        self._activity = activity
        self._theme = theme
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(6)

        if activity.source:
            v.addWidget(label(activity.source.upper(),
                              color=QColor(theme.text_dim),
                              size=10, weight=600, letter=1.0))

        v.addWidget(label(activity.title or "Now playing",
                          color=QColor(theme.text_primary),
                          size=15, weight=600))
        artist = activity.data.get("artist", "")
        if artist:
            v.addWidget(label(artist, color=QColor(theme.text_secondary), size=12))

        # Progress bar
        self._progress = _ProgressBar(theme, accent=theme.palette.active)
        elapsed = activity.data.get("elapsed_s", 0.0)
        duration = activity.data.get("duration_s", 0.0) or 1.0
        self._progress.set_progress(elapsed / duration if duration else 0.0)
        v.addWidget(self._progress)

        # Time row + transport
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(hms(elapsed),
                            color=QColor(theme.text_dim), size=11))
        row.addStretch(1)
        row.addWidget(label("-" + hms(max(0, duration - elapsed)),
                            color=QColor(theme.text_dim), size=11))
        v.addLayout(row)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addStretch(1)
        for glyph in ("⏮", "⏯" if activity.data.get("playing", True) else "▶", "⏭"):
            btn = _GlyphButton(glyph, theme)
            controls.addWidget(btn)
        controls.addStretch(1)
        v.addLayout(controls)


class _ProgressBar(QWidget):
    def __init__(self, theme: Theme, *, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._accent = accent
        self._progress = 0.0
        self.setFixedHeight(4)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def set_progress(self, v: float) -> None:
        self._progress = max(0.0, min(1.0, float(v)))
        self.update()

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        radius = rect.height() / 2
        path = QPainterPath()
        path.addRoundedRect(rect.toRectF(), radius, radius)
        p.fillPath(path, QColor(255, 255, 255, 26))
        if self._progress > 0:
            fill = rect.toRectF()
            fill.setWidth(rect.width() * self._progress)
            fpath = QPainterPath()
            fpath.addRoundedRect(fill, radius, radius)
            p.fillPath(fpath, self._accent)


class _GlyphButton(QPushButton):
    def __init__(self, glyph: str, theme: Theme, parent=None) -> None:
        super().__init__(glyph, parent)
        self._theme = theme
        self.setFixedSize(36, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        c = theme.text_primary
        self.setStyleSheet(
            f"QPushButton {{ background: rgba(255,255,255,18); border: none; "
            f"border-radius: 14px; color: rgba({c.red()},{c.green()},{c.blue()},255); "
            f"font-size: 14px; }} "
            f"QPushButton:hover {{ background: rgba(255,255,255,30); }} "
            f"QPushButton:pressed {{ background: rgba(255,255,255,12); }}"
        )
