"""Battery / charging renderer."""

from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .base import ActivityRenderer, label


class BatteryRenderer(ActivityRenderer):
    compact_size = QSize(220, 40)
    expanded_size = QSize(320, 110)

    def accent(self):
        if self.activity.data.get("charging"):
            return self.theme.palette.success
        if self.activity.data.get("low"):
            return self.theme.palette.error
        return self.theme.palette.active

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_BatteryGlyph(self.activity, self.accent()))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(label(self.activity.title or "Battery",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600))
        col.addWidget(label(self.activity.subtitle,
                            color=QColor(self.theme.text_secondary), size=11))
        h.addLayout(col, 1)
        return w


class _BatteryGlyph(QWidget):
    def __init__(self, activity, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        self._activity = activity
        self._accent = accent
        self.setFixedSize(32, 18)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = QRectF(1, 3, self.width() - 6, self.height() - 6)
        cap = QRectF(self.width() - 4, 6, 3, self.height() - 12)
        pen = QPen(QColor(255, 255, 255, 130))
        pen.setWidthF(1.2)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(body, 2.5, 2.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255, 130))
        p.drawRoundedRect(cap, 1.5, 1.5)

        percent = max(0.0, min(1.0, float(self._activity.data.get("percent", 0)) / 100.0))
        fill = QRectF(body.x() + 1.5, body.y() + 1.5,
                      max(0.0, (body.width() - 3.0) * percent),
                      body.height() - 3.0)
        p.setBrush(self._accent)
        p.drawRoundedRect(fill, 1.6, 1.6)

        if self._activity.data.get("charging"):
            p.setPen(QColor(0, 0, 0, 220))
            font = p.font()
            font.setPointSize(8)
            font.setBold(True)
            p.setFont(font)
            p.drawText(body, int(Qt.AlignmentFlag.AlignCenter), "⚡")
