"""Catch-all renderer for activities without a dedicated kind."""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .base import ActivityRenderer, label


class GenericRenderer(ActivityRenderer):
    compact_size = QSize(240, 40)
    expanded_size = QSize(360, 110)

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_Dot(self.accent()))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(label(self.activity.title or "Activity",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600))
        if self.activity.subtitle:
            col.addWidget(label(self.activity.subtitle,
                                color=QColor(self.theme.text_secondary), size=11))
        h.addLayout(col, 1)
        return w


class _Dot(QWidget):
    def __init__(self, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._accent = accent
        self.setFixedSize(10, 10)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._accent)
        p.drawEllipse(0, 0, self.width(), self.height())
