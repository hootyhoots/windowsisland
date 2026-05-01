"""File transfer / progress renderer."""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget

from .base import ActivityRenderer, fmt_bytes, label


class TransferRenderer(ActivityRenderer):
    compact_size = QSize(280, 44)
    expanded_size = QSize(420, 130)

    def accent(self):
        return self.theme.palette.active

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        v = QVBoxLayout(w)
        v.setContentsMargins(14, 5, 14, 5)
        v.setSpacing(2)

        progress = float(self.activity.data.get("progress", 0.0))
        direction = self.activity.data.get("direction", "download")
        glyph = "↓" if direction in ("download", "receive") else "↑"

        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(label(glyph, color=QColor(self.accent()),
                            size=13, weight=700))
        top.addWidget(label(self.activity.title or "Transfer",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600), 1)
        top.addWidget(label(f"{int(progress * 100)}%",
                            color=QColor(self.theme.text_secondary), size=11))
        v.addLayout(top)

        bar = _Bar(self.theme, accent=self.accent())
        bar.set_progress(progress)
        v.addWidget(bar)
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
        v.addWidget(label(self.activity.title or "Transfer",
                          color=QColor(self.theme.text_primary),
                          size=15, weight=600))

        peer = self.activity.data.get("peer", "")
        if peer:
            direction = self.activity.data.get("direction", "download")
            arrow = "from" if direction in ("download", "receive") else "to"
            v.addWidget(label(f"{arrow} {peer}",
                              color=QColor(self.theme.text_secondary), size=12))

        progress = float(self.activity.data.get("progress", 0.0))
        bar = _Bar(self.theme, accent=self.accent())
        bar.set_progress(progress)
        v.addWidget(bar)

        total = int(self.activity.data.get("total_bytes", 0))
        done = int(self.activity.data.get("transferred_bytes", 0))
        row = QHBoxLayout()
        row.addWidget(label(f"{fmt_bytes(done)} of {fmt_bytes(total)}",
                            color=QColor(self.theme.text_dim), size=11))
        row.addStretch(1)
        row.addWidget(label(f"{int(progress * 100)}%",
                            color=QColor(self.theme.text_dim), size=11))
        v.addLayout(row)
        return w


class _Bar(QWidget):
    def __init__(self, theme, *, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._accent = accent
        self._progress = 0.0
        self.setFixedHeight(6)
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
            fr = rect.toRectF()
            fr.setWidth(rect.width() * self._progress)
            fpath = QPainterPath()
            fpath.addRoundedRect(fr, radius, radius)
            p.fillPath(fpath, self._accent)
