"""Transient success-confirmation renderer (checkmark pop)."""

from __future__ import annotations

import math

from PyQt6.QtCore import QPropertyAnimation, QSize, Qt, pyqtProperty
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QWidget

from .base import ActivityRenderer, label


class ConfirmationRenderer(ActivityRenderer):
    compact_size = QSize(240, 40)
    expanded_size = QSize(280, 90)

    def accent(self):
        return self.theme.palette.success

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_Check(self.accent()))
        h.addWidget(label(self.activity.title or "Done",
                          color=QColor(self.theme.text_primary),
                          size=12, weight=600), 1)
        return w


class _Check(QWidget):
    """Animated draw-on checkmark inside a coloured circle."""

    def __init__(self, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._accent = accent
        self._t: float = 0.0
        self.setFixedSize(22, 22)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        anim = QPropertyAnimation(self, b"t", self)
        anim.setDuration(450)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start()
        self._anim = anim

    def get_t(self) -> float:
        return self._t

    def set_t(self, v: float) -> None:
        self._t = float(v)
        self.update()

    t = pyqtProperty(float, fget=get_t, fset=set_t)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ease = 1 - (1 - self._t) ** 3
        # Circle scales in from 0.6 -> 1.0
        scale = 0.6 + 0.4 * ease
        side = int(self.width() * scale)
        x = (self.width() - side) // 2
        y = (self.height() - side) // 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._accent)
        p.drawEllipse(x, y, side, side)
        # Tick draws on as ease passes 0.4
        tick_t = max(0.0, (ease - 0.4) / 0.6)
        if tick_t <= 0:
            return
        pen = QPen(QColor(8, 16, 12, 230))
        pen.setWidthF(2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        cx, cy = self.width() / 2, self.height() / 2
        # Two-segment path; reveal in two halves.
        a = (cx - 4, cy + 1)
        b = (cx - 1, cy + 4)
        c = (cx + 5, cy - 3)
        if tick_t <= 0.5:
            f = tick_t / 0.5
            ex = a[0] + (b[0] - a[0]) * f
            ey = a[1] + (b[1] - a[1]) * f
            p.drawLine(int(a[0]), int(a[1]), int(ex), int(ey))
        else:
            p.drawLine(int(a[0]), int(a[1]), int(b[0]), int(b[1]))
            f = (tick_t - 0.5) / 0.5
            ex = b[0] + (c[0] - b[0]) * f
            ey = b[1] + (c[1] - b[1]) * f
            p.drawLine(int(b[0]), int(b[1]), int(ex), int(ey))
