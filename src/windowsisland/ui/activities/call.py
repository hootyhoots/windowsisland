"""Call / communication renderer.

Compact: avatar circle + caller name + state.
Expanded: full call card with Answer / Decline (incoming) or Mute /
End (ongoing).
"""

from __future__ import annotations

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from .base import ActivityRenderer, hms, label


class CallRenderer(ActivityRenderer):
    compact_size = QSize(280, 44)
    expanded_size = QSize(440, 160)

    def accent(self):
        state = self.activity.data.get("state", "incoming")
        if state == "incoming":
            return self.theme.palette.success
        if state == "ended":
            return self.theme.palette.error
        return self.theme.palette.active

    def build_compact(self, parent=None):
        w = QWidget(parent)
        w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(12, 4, 14, 4)
        h.setSpacing(10)
        h.addWidget(_Avatar(self.activity.title or "?", self.accent()))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.setContentsMargins(0, 0, 0, 0)
        col.addWidget(label(self.activity.title or "Caller",
                            color=QColor(self.theme.text_primary),
                            size=12, weight=600))
        state = self.activity.data.get("state", "incoming")
        if state == "ongoing":
            sub = hms(self.activity.data.get("elapsed_s", 0.0))
        else:
            sub = state.title()
        col.addWidget(label(sub,
                            color=QColor(self.theme.text_secondary), size=11))
        h.addLayout(col, 1)
        return w

    def build_expanded(self, parent=None):
        return _CallExpanded(self.activity, self.theme, parent=parent)


class _Avatar(QWidget):
    def __init__(self, name: str, accent: QColor, parent=None) -> None:
        super().__init__(parent)
        initials = "".join(p[0] for p in name.split()[:2]).upper() or "?"
        self._initials = initials
        self._accent = accent
        self.setFixedSize(28, 28)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._accent)
        p.drawEllipse(0, 0, self.width(), self.height())
        p.setPen(QColor(0, 0, 0, 220))
        font = p.font()
        font.setPointSize(9)
        font.setBold(True)
        p.setFont(font)
        p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), self._initials)


class _CallExpanded(QWidget):

    answered = pyqtSignal(str)
    declined = pyqtSignal(str)
    muted = pyqtSignal(str, bool)
    ended = pyqtSignal(str)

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

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(_Avatar(activity.title or "?",
                               theme.palette.success
                               if activity.data.get("state") == "incoming"
                               else theme.palette.active))
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label(activity.title or "Caller",
                            color=QColor(theme.text_primary),
                            size=15, weight=600))
        state = activity.data.get("state", "incoming")
        sub = hms(activity.data.get("elapsed_s", 0.0)) if state == "ongoing" else state.title()
        col.addWidget(label(sub, color=QColor(theme.text_secondary), size=12))
        head.addLayout(col, 1)
        v.addLayout(head)

        row = QHBoxLayout()
        row.setSpacing(10)
        if state == "incoming":
            row.addStretch(1)
            decline = _CallButton("Decline", theme, kind="end")
            decline.clicked.connect(lambda: self.declined.emit(activity.activity_id))
            row.addWidget(decline)
            answer = _CallButton("Answer", theme, kind="answer")
            answer.clicked.connect(lambda: self.answered.emit(activity.activity_id))
            row.addWidget(answer)
            row.addStretch(1)
        else:
            mute_label = "Unmute" if activity.data.get("muted") else "Mute"
            row.addStretch(1)
            mute_btn = _CallButton(mute_label, theme, kind="neutral")
            mute_btn.clicked.connect(
                lambda: self.muted.emit(activity.activity_id,
                                        not activity.data.get("muted", False)))
            row.addWidget(mute_btn)
            end = _CallButton("End", theme, kind="end")
            end.clicked.connect(lambda: self.ended.emit(activity.activity_id))
            row.addWidget(end)
            row.addStretch(1)
        v.addLayout(row)


class _CallButton(QPushButton):
    def __init__(self, text: str, theme, *, kind: str = "neutral", parent=None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        self.setMinimumWidth(110)
        if kind == "answer":
            bg = (114, 207, 144)
        elif kind == "end":
            bg = (244, 95, 95)
        else:
            bg = (90, 90, 96)
        self.setStyleSheet(
            f"QPushButton {{ background: rgb({bg[0]},{bg[1]},{bg[2]}); "
            f"color: rgba(255,255,255,235); border: none; border-radius: 17px; "
            f"font-weight: 600; }} "
            f"QPushButton:hover {{ background: rgb({min(255, bg[0]+15)},"
            f"{min(255, bg[1]+15)},{min(255, bg[2]+15)}); }}"
        )
