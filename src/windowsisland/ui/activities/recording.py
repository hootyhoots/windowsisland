"""Voice recording / mic-in-use renderer."""

from __future__ import annotations

import math
import random

from PyQt6.QtCore import QPropertyAnimation, QSize, Qt, pyqtProperty
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .base import ActivityRenderer, hms, label


class RecordingRenderer(ActivityRenderer):
    compact_size = QSize(220, 40)
    expanded_size = QSize(380, 130)

    def accent(self):
        return self.theme.palette.error

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_PulseDot(self.theme, self.accent()))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(label("Recording",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600))
        col.addWidget(label(hms(self.activity.data.get("elapsed_s", 0.0)),
                            color=QColor(self.theme.text_secondary), size=11))
        h.addLayout(col, 1)
        h.addWidget(_Waveform(self.theme, self.accent(),
                              level=float(self.activity.data.get("level", 0.0))))
        return w

    def build_expanded(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(6)
        v.addWidget(label((self.activity.source or "Microphone").upper(),
                          color=QColor(self.theme.text_dim),
                          size=10, weight=600, letter=1.0))
        v.addWidget(label("Recording",
                          color=QColor(self.theme.text_primary),
                          size=15, weight=600))
        v.addWidget(label(hms(self.activity.data.get("elapsed_s", 0.0),
                              force_hours=True),
                          color=QColor(self.accent()), size=24, weight=400))
        wf = _Waveform(self.theme, self.accent(),
                       level=float(self.activity.data.get("level", 0.0)),
                       wide=True)
        v.addWidget(wf)
        return w


class _PulseDot(QWidget):
    """Solid red dot that softly pulses."""

    def __init__(self, theme, accent, parent=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._accent = accent
        self._pulse: float = 0.0
        self.setFixedSize(14, 14)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        anim = QPropertyAnimation(self, b"pulse", self)
        anim.setDuration(1100)
        anim.setStartValue(0.0)
        anim.setKeyValueAt(0.5, 1.0)
        anim.setEndValue(0.0)
        anim.setLoopCount(-1)
        anim.start()
        self._anim = anim

    def get_pulse(self) -> float:
        return self._pulse

    def set_pulse(self, v: float) -> None:
        self._pulse = float(v)
        self.update()

    pulse = pyqtProperty(float, fget=get_pulse, fset=set_pulse)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2
        halo_r = 4 + 3 * self._pulse
        halo = QColor(self._accent)
        halo.setAlpha(int(90 * (1 - self._pulse * 0.7)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(int(cx - halo_r), int(cy - halo_r),
                      int(halo_r * 2), int(halo_r * 2))
        p.setBrush(self._accent)
        p.drawEllipse(int(cx - 3), int(cy - 3), 6, 6)


class _Waveform(QWidget):
    def __init__(self, theme, accent, *, level: float = 0.0,
                 wide: bool = False, parent=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._accent = accent
        self._level = max(0.0, min(1.0, level))
        self._phase: float = 0.0
        self.setFixedHeight(18)
        self.setMinimumWidth(120 if wide else 60)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        anim = QPropertyAnimation(self, b"phase", self)
        anim.setDuration(700)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setLoopCount(-1)
        anim.start()
        self._anim = anim
        random.seed(1)
        self._jitter = [random.random() for _ in range(64)]

    def get_phase(self) -> float:
        return self._phase

    def set_phase(self, v: float) -> None:
        self._phase = float(v)
        self.update()

    phase = pyqtProperty(float, fget=get_phase, fset=set_phase)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        bars = max(8, self.width() // 5)
        cx, cy = self.width() / bars, self.height() / 2
        for i in range(bars):
            j = self._jitter[i % len(self._jitter)]
            theta = (self._phase * math.tau) + i * 0.4
            amp = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(theta) * (0.4 + j * 0.6))
            amp *= 0.4 + 0.6 * (self._level if self._level > 0 else 0.6)
            h = max(2.0, amp * (self.height() - 2))
            x = i * cx + cx / 2 - 1.5
            p.setBrush(self._accent)
            p.drawRoundedRect(int(x), int(cy - h / 2), 3, int(h), 1.5, 1.5)
