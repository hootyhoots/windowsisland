"""Turn-by-turn navigation renderer."""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .base import ActivityRenderer, label


class NavigationRenderer(ActivityRenderer):
    compact_size = QSize(300, 44)
    expanded_size = QSize(420, 130)

    def accent(self):
        return self.theme.palette.active

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(12, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_TurnArrow(self.accent()))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(label(self.activity.title or "Continue straight",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600))
        col.addWidget(label(self.activity.data.get("distance_text", ""),
                            color=QColor(self.theme.text_secondary), size=11))
        h.addLayout(col, 1)
        h.addWidget(label(self.activity.data.get("eta_text", ""),
                          color=QColor(self.accent()), size=12, weight=600))
        return w


class _TurnArrow(QWidget):
    def __init__(self, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._accent = accent
        self.setFixedSize(28, 28)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._accent.red(), self._accent.green(),
                          self._accent.blue(), 50))
        p.drawEllipse(0, 0, self.width(), self.height())
        p.setPen(QColor(self._accent))
        font = p.font()
        font.setPointSize(13)
        font.setBold(True)
        p.setFont(font)
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "↗")
