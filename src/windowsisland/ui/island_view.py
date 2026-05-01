"""The visual island itself.

Responsibilities:
  * Paint the pill-shaped translucent background with a soft inner stroke.
  * Host a :class:`CardStack` and swap cards based on
    :class:`~windowsisland.state.IslandStatus`.
  * Expose user-action signals (approve / deny / dismiss / toggle).
  * Compute the *content size* it would like to be at — the surrounding
    :class:`IslandWindow` reads this and animates the host window.

This widget never repositions itself; placement is the window's job.
"""

from __future__ import annotations

from PyQt6.QtCore import QRect, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from ..events import IslandEvent
from ..state import IslandState, IslandStatus
from .cards import ApprovalCard, CardStack, IdleCard, StatusCard
from .theme import Theme


class IslandView(QWidget):

    approved = pyqtSignal(str)
    denied = pyqtSignal(str)
    dismissed = pyqtSignal()
    toggle_expand_requested = pyqtSignal()

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._status = IslandStatus()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._stack = CardStack(theme, self)

        self._idle_card = IdleCard(theme, self)
        self._status_card = StatusCard(theme, self)
        self._approval_card = ApprovalCard(theme, self)
        self._approval_card.approved.connect(self.approved)
        self._approval_card.denied.connect(self.denied)

        self._stack.show_card(self._idle_card, duration_ms=1)

    # ------------------------------------------------------------------ size
    def desired_size(self, status: IslandStatus) -> QSize:
        """Return the *content* size we'd like to be at for this status."""
        t = self._theme
        if status.primary in (IslandState.HIDDEN, IslandState.IDLE):
            w, h = t.idle_width, t.idle_height
        elif status.primary == IslandState.NEEDS_APPROVAL:
            w, h = t.approval_width, t.approval_height
        elif status.primary == IslandState.NOTIFICATION:
            w, h = t.notification_width, t.notification_height
        elif status.primary == IslandState.ACTIVE:
            w, h = t.idle_width + 80, t.idle_height
        else:  # RUNNING / SUCCESS / ERROR
            w, h = t.notification_width, t.notification_height

        if status.expanded:
            w = max(w, t.expanded_width)
            h = max(h, t.expanded_height)
        return QSize(w, h)

    # ------------------------------------------------------------------ apply state
    def apply_status(self, status: IslandStatus, *, swap_ms: int,
                     reduced_motion: bool) -> None:
        prev = self._status
        self._status = status
        event = status.current_event

        # pick card
        if status.primary == IslandState.NEEDS_APPROVAL:
            card = self._approval_card
        elif status.primary in (IslandState.HIDDEN, IslandState.IDLE):
            card = self._idle_card
        else:
            card = self._status_card

        card.apply_event(event)
        # Update the dot inside whichever card is now showing.
        card.dot.apply_state(status.primary, reduced_motion=reduced_motion)

        # Only animate a swap if the card is actually changing.
        cur = getattr(self._stack, "_current", None)
        if cur is not card:
            self._stack.show_card(card, duration_ms=swap_ms)
        self.update()

    def resizeEvent(self, event):  # noqa: N802
        self._stack.setGeometry(self.rect())
        super().resizeEvent(event)

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect()
        radius = min(rect.height() / 2, 22.0)
        path = QPainterPath()
        path.addRoundedRect(rect.adjusted(0, 0, 0, 0).toRectF(), radius, radius)

        bg = QColor(self._theme.background)
        # Slightly more opaque when in needs-approval to draw the eye.
        if self._status.primary == IslandState.NEEDS_APPROVAL:
            bg = QColor(18, 14, 16, 245)
        painter.fillPath(path, bg)

        # Inner edge highlight — 1 px stroke just inside the rect.
        edge_path = QPainterPath()
        edge_rect = rect.toRectF().adjusted(0.5, 0.5, -0.5, -0.5)
        edge_path.addRoundedRect(edge_rect, radius - 0.5, radius - 0.5)
        pen = QPen(self._theme.edge_highlight)
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(edge_path)

        # Subtle accent ring when in NEEDS_APPROVAL — implies urgency
        # without resorting to flashing.
        if self._status.primary == IslandState.NEEDS_APPROVAL:
            pal = self._theme.palette
            ring = QPen(QColor(pal.waiting.red(), pal.waiting.green(),
                               pal.waiting.blue(), 110))
            ring.setWidthF(1.4)
            painter.setPen(ring)
            painter.drawPath(edge_path)

    # ------------------------------------------------------------------ input
    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_expand_requested.emit()
        super().mousePressEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.dismissed.emit()
            return
        if key == Qt.Key.Key_Return or key == Qt.Key.Key_Enter:
            # If approval card is up, default = Approve.
            if self._status.primary == IslandState.NEEDS_APPROVAL:
                ev: IslandEvent | None = self._status.current_event
                if ev is not None:
                    self.approved.emit(ev.event_id)
                    return
        super().keyPressEvent(event)
