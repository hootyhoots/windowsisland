"""Timer / countdown renderer."""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .base import ActivityRenderer, hms, label


class TimerRenderer(ActivityRenderer):
    compact_size = QSize(220, 40)
    expanded_size = QSize(380, 130)

    def accent(self):
        return self.theme.palette.waiting

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_TimerRing(self.theme, self.activity, accent=self.accent()))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(label(self.activity.title or "Timer",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600))
        remaining = self.activity.data.get("remaining_s", 0.0)
        col.addWidget(label(hms(remaining),
                            color=QColor(self.theme.text_secondary), size=11))
        h.addLayout(col, 1)
        return w

    def build_expanded(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(6)
        if self.activity.source:
            v.addWidget(label(self.activity.source.upper(),
                              color=QColor(self.theme.text_dim),
                              size=10, weight=600, letter=1.0))
        v.addWidget(label(self.activity.title or "Timer",
                          color=QColor(self.theme.text_primary),
                          size=15, weight=600))
        remaining = self.activity.data.get("remaining_s", 0.0)
        v.addWidget(label(hms(remaining, force_hours=True),
                          color=QColor(self.theme.text_primary),
                          size=28, weight=300))
        paused = self.activity.data.get("paused", False)
        v.addWidget(label("Paused" if paused else "Running",
                          color=QColor(self.theme.text_secondary), size=12))
        return w


class _TimerRing(QWidget):
    """Mini circular progress ring shown in the compact view."""

    def __init__(self, theme, activity, *, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._activity = activity
        self._accent = accent
        self.setFixedSize(28, 28)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):  # noqa: N802
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(2.5, 2.5, self.width() - 5.0, self.height() - 5.0)

        bg = QPen(QColor(255, 255, 255, 36))
        bg.setWidthF(2.4)
        bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(bg)
        p.drawEllipse(rect)

        total = max(0.001, float(self._activity.data.get("total_s", 1.0)))
        remaining = max(0.0, float(self._activity.data.get("remaining_s", 0.0)))
        progress = max(0.0, min(1.0, remaining / total))

        fg = QPen(self._accent)
        fg.setWidthF(2.4)
        fg.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(fg)
        # Qt arc API uses 1/16 degree integer units; start at 12 o'clock.
        span = int(-360 * 16 * progress)
        p.drawArc(rect, 90 * 16, span)
