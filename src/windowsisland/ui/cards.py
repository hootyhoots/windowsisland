"""Card widgets shown inside the island for each state.

Each card is a self-contained ``QWidget`` with no knowledge of window
chrome — the surrounding :class:`IslandView` is responsible for sizing
and animating the host window. Cards expose Qt signals for any actions
they offer (approve/deny/dismiss/...).
"""

from __future__ import annotations

from PyQt6.QtCore import (
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..events import IslandEvent
from .indicator import StatusDot
from .theme import Theme


# ---------------------------------------------------------------------------
# Buttons
# ---------------------------------------------------------------------------


class _PillButton(QPushButton):
    """A flat translucent pill button with hover/press feedback.

    Uses Qt stylesheet only for non-painted properties (focus border) and
    paints the background ourselves so we get a real rounded shape with
    no native chrome.
    """

    def __init__(self, label: str, theme: Theme, *, kind: str = "neutral",
                 parent: QWidget | None = None) -> None:
        super().__init__(label, parent)
        self._theme = theme
        self._kind = kind
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMinimumHeight(30)
        font = QFont(self.font())
        font.setPointSizeF(font.pointSizeF() * 0.95)
        font.setWeight(QFont.Weight.Medium)
        self.setFont(font)

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)

        if self._kind == "danger":
            bg = self._theme.danger_bg_hover if self.underMouse() else self._theme.danger_bg
            text = QColor(255, 200, 200)
        elif self._kind == "accept":
            bg = self._theme.accept_bg_hover if self.underMouse() else self._theme.accept_bg
            text = QColor(210, 245, 225)
        else:
            bg = (self._theme.button_bg_pressed if self.isDown()
                  else self._theme.button_bg_hover if self.underMouse()
                  else self._theme.button_bg)
            text = self._theme.text_primary

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg)
        radius = rect.height() / 2
        painter.drawRoundedRect(rect, radius, radius)

        if self.hasFocus():
            pen = QPen(QColor(255, 255, 255, 110))
            pen.setWidth(1)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect, radius, radius)

        painter.setPen(text)
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), self.text())


# ---------------------------------------------------------------------------
# Card base
# ---------------------------------------------------------------------------


class BaseCard(QWidget):
    """Common scaffolding: status dot, primary text column.

    Subclasses are responsible for installing a layout. The base class
    only constructs the shared widgets and styles them.
    """

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        self.dot = StatusDot(theme, self)

        self.title_label = QLabel("", self)
        self.summary_label = QLabel("", self)
        self.title_label.setStyleSheet(self._title_qss())
        self.summary_label.setStyleSheet(self._summary_qss())
        self.title_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        self.summary_label.setWordWrap(True)

    # ------------------------------------------------------------------ layout
    def _install_simple_layout(self) -> None:
        """Default layout used by simple cards: dot + (title, summary)."""
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 8)
        outer.setSpacing(10)

        outer.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.summary_label)
        outer.addLayout(text_col, 1)

    # ------------------------------------------------------------------ styling
    def _title_qss(self) -> str:
        c = self._theme.text_primary
        return (f"QLabel {{ color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()}); "
                f"font-size: 13px; font-weight: 600; letter-spacing: 0.1px; }}")

    def _summary_qss(self) -> str:
        c = self._theme.text_secondary
        return (f"QLabel {{ color: rgba({c.red()},{c.green()},{c.blue()},{c.alpha()}); "
                f"font-size: 12px; }}")


# ---------------------------------------------------------------------------
# Concrete cards
# ---------------------------------------------------------------------------


class IdleCard(BaseCard):
    """The resting capsule: dot + minimal label."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(theme, parent)
        self._install_simple_layout()
        self.title_label.setText("Claude")
        self.summary_label.hide()

    def apply_event(self, event: IslandEvent | None) -> None:
        if event and event.session:
            # Keep idle text compact.
            self.title_label.setText(event.session.split("·")[0].strip()[:24] or "Claude")
        else:
            self.title_label.setText("Claude")


class StatusCard(BaseCard):
    """Used for ACTIVE / RUNNING / SUCCESS / ERROR / NOTIFICATION states."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(theme, parent)
        self._install_simple_layout()

    def apply_event(self, event: IslandEvent | None) -> None:
        if event is None:
            self.title_label.setText("Claude")
            self.summary_label.setText("")
            self.summary_label.setVisible(False)
            return
        self.title_label.setText(event.title or event.kind.value.replace("_", " ").title())
        if event.summary:
            self.summary_label.setText(event.summary)
            self.summary_label.setVisible(True)
        else:
            self.summary_label.setVisible(False)


class ApprovalCard(BaseCard):
    """High-attention card with Approve/Deny actions."""

    approved = pyqtSignal(str)   # event_id
    denied = pyqtSignal(str)
    dismissed = pyqtSignal(str)

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(theme, parent)
        self._event_id: str = ""

        self.tool_label = QLabel("", self)
        self.tool_label.setStyleSheet(
            f"QLabel {{ color: rgba(255,184,76,220); font-size: 11px; "
            f"font-weight: 600; letter-spacing: 0.4px; }}")

        self.approve_btn = _PillButton("Approve", theme, kind="accept", parent=self)
        self.deny_btn = _PillButton("Deny", theme, kind="danger", parent=self)
        self.approve_btn.clicked.connect(lambda: self.approved.emit(self._event_id))
        self.deny_btn.clicked.connect(lambda: self.denied.emit(self._event_id))

        self._install_layout()

    def _install_layout(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 10, 14, 10)
        outer.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        text_col.addWidget(self.tool_label)
        text_col.addWidget(self.title_label)
        text_col.addWidget(self.summary_label)
        top.addLayout(text_col, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch(1)
        btn_row.addWidget(self.deny_btn)
        btn_row.addWidget(self.approve_btn)

        outer.addLayout(top)
        outer.addLayout(btn_row)

    def apply_event(self, event: IslandEvent | None) -> None:
        if event is None:
            self._event_id = ""
            self.tool_label.setText("")
            self.title_label.setText("Approval needed")
            self.summary_label.setText("")
            return
        self._event_id = event.event_id
        self.tool_label.setText((event.tool or "ACTION").upper())
        self.title_label.setText(event.title or "Approval needed")
        self.summary_label.setText(event.summary)
        self.summary_label.setVisible(bool(event.summary))


# ---------------------------------------------------------------------------
# Container with a fade-swap between cards
# ---------------------------------------------------------------------------


class CardStack(QWidget):
    """Stacks card widgets and fades between them."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._current: QWidget | None = None

    def show_card(self, card: QWidget, *, duration_ms: int) -> None:
        # Place new card beneath, then fade the old one out and the new in.
        card.setParent(self)
        card.setGeometry(self.rect())
        card.show()
        if self._current is not None and self._current is not card:
            old = self._current
            self._fade(old, end=0.0, duration_ms=duration_ms,
                       on_done=lambda: (old.hide(), old.setParent(None)))
        # Always start the new card hidden then fade in for clean transitions.
        self._set_opacity(card, 0.0)
        self._fade(card, end=1.0, duration_ms=duration_ms)
        self._current = card

    def resizeEvent(self, event):  # noqa: N802
        if self._current is not None:
            self._current.setGeometry(self.rect())
        super().resizeEvent(event)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _ensure_effect(widget: QWidget):
        from PyQt6.QtWidgets import QGraphicsOpacityEffect
        effect = widget.graphicsEffect()
        if not isinstance(effect, QGraphicsOpacityEffect):
            effect = QGraphicsOpacityEffect(widget)
            widget.setGraphicsEffect(effect)
        return effect

    def _set_opacity(self, widget: QWidget, value: float) -> None:
        self._ensure_effect(widget).setOpacity(value)

    def _fade(self, widget: QWidget, *, end: float, duration_ms: int, on_done=None):
        effect = self._ensure_effect(widget)
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(max(1, duration_ms))
        anim.setStartValue(effect.opacity())
        anim.setEndValue(end)
        if on_done is not None:
            anim.finished.connect(on_done)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
