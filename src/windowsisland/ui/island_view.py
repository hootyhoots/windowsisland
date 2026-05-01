"""IslandView — paints the island and routes Activities to renderers.

The view supports three visual layouts:

* **single** — one rounded pill containing one renderer's compact widget
  (or expanded widget if expanded).
* **dual_compact** — two rounded pills with a transparent gap between
  them. Left = primary compact, right = secondary orb.
* **dual_focused** — main pill = focused activity's expanded widget;
  small detached orb = the other activity, click to switch focus.

The view paints its own backgrounds (fully transparent gap between
left/right pills) and dispatches mouse clicks to the right slot.
"""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import (
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QWidget

from ..activity import Activity, ActivityKind
from ..activity_manager import IslandStatus
from .activities import renderer_for
from .theme import Theme


# Visual gap between primary and secondary pills in dual layouts.
DUAL_GAP = 8


class IslandView(QWidget):

    clicked_primary = pyqtSignal()
    clicked_secondary = pyqtSignal()
    dismissed = pyqtSignal()

    # Per-call signals from inline call cards.
    call_answered = pyqtSignal(str)
    call_declined = pyqtSignal(str)
    call_muted = pyqtSignal(str, bool)
    call_ended = pyqtSignal(str)

    def __init__(self, theme: Theme, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._status = IslandStatus()
        self._primary_widget: QWidget | None = None
        self._secondary_widget: QWidget | None = None
        # Painted rects: tracked so paintEvent + hit-testing agree.
        self._primary_rect = QRect()
        self._secondary_rect = QRect()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    # ------------------------------------------------------------------ sizing
    def desired_size(self, status: IslandStatus, theme: Theme) -> QSize:
        """Compute the *content* size we'd like for this status."""
        # Idle
        if status.primary is None and status.transient_alert is None:
            return QSize(theme.idle_width, theme.idle_height)

        # Transient alerts visually overlay the island. While one is active,
        # we render only the alert (sized from its renderer) — live activities
        # remain in the manager and pop back into view automatically when the
        # alert expires.
        if status.transient_alert is not None:
            r = renderer_for(status.transient_alert, theme)
            return r.compact_size

        primary = status.focused_activity or status.primary
        secondary = status.secondary if status.primary is not None else None
        # If focus is secondary, swap visually.
        if status.focus == "secondary" and status.secondary is not None:
            primary = status.secondary
            secondary = status.primary

        prim_r = renderer_for(primary, theme)

        if secondary is None:
            base = prim_r.expanded_size if status.expanded else prim_r.compact_size
            return base

        sec_r = renderer_for(secondary, theme)
        if status.expanded:
            # Focused expanded card + detached orb beside it.
            w = prim_r.expanded_size.width() + DUAL_GAP + sec_r.orb_size.width()
            h = max(prim_r.expanded_size.height(), sec_r.orb_size.height())
            return QSize(w, h)
        # Dual compact: compact pill + small orb
        w = prim_r.compact_size.width() + DUAL_GAP + sec_r.orb_size.width()
        h = max(prim_r.compact_size.height(), sec_r.orb_size.height())
        return QSize(w, h)

    # ------------------------------------------------------------------ apply
    def apply_status(self, status: IslandStatus, *, swap_ms: int,
                     reduced_motion: bool) -> None:
        old = self._status
        self._status = status

        # Tear down old child widgets cleanly.
        for w in (self._primary_widget, self._secondary_widget):
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._primary_widget = None
        self._secondary_widget = None

        # Transient alert shown alone, even if live activities exist.
        if status.transient_alert is not None:
            r = renderer_for(status.transient_alert, self._theme)
            self._primary_widget = r.build_compact(self)
            self._primary_widget.show()
        else:
            primary, secondary = self._effective_slots(status)
            if primary is not None:
                r = renderer_for(primary, self._theme)
                if status.expanded and status.primary is not None:
                    self._primary_widget = r.build_expanded(self)
                else:
                    self._primary_widget = r.build_compact(self)
                self._wire_call_signals(self._primary_widget)
                self._primary_widget.show()
            if secondary is not None:
                r = renderer_for(secondary, self._theme)
                self._secondary_widget = r.build_orb(self)
                self._secondary_widget.show()

        # Fade-in for the new content.
        if not reduced_motion:
            for w in (self._primary_widget, self._secondary_widget):
                if w is None:
                    continue
                self._fade_in(w, duration_ms=swap_ms)

        self._relayout_children()
        self.update()

    # ------------------------------------------------------------------ helpers
    def _effective_slots(self, status: IslandStatus) -> tuple[Activity | None, Activity | None]:
        """Visual slots after the focus swap is applied."""
        primary, secondary = status.primary, status.secondary
        if status.focus == "secondary" and secondary is not None:
            primary, secondary = secondary, primary
        return primary, secondary

    def _wire_call_signals(self, widget: QWidget | None) -> None:
        if widget is None:
            return
        if hasattr(widget, "answered"):
            widget.answered.connect(self.call_answered)
        if hasattr(widget, "declined"):
            widget.declined.connect(self.call_declined)
        if hasattr(widget, "muted"):
            widget.muted.connect(self.call_muted)
        if hasattr(widget, "ended"):
            widget.ended.connect(self.call_ended)

    def _fade_in(self, widget: QWidget, *, duration_ms: int) -> None:
        effect = QGraphicsOpacityEffect(widget)
        effect.setOpacity(0.0)
        widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(max(1, duration_ms))
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def _relayout_children(self) -> None:
        rect = self.rect()
        primary, secondary = self._effective_slots(self._status)
        if (primary is None and self._status.transient_alert is not None
                and self._primary_widget is not None):
            self._primary_rect = rect
            self._secondary_rect = QRect()
            self._primary_widget.setGeometry(rect)
            return

        if primary is None:
            # Idle — nothing to lay out beyond the painted pill.
            self._primary_rect = rect
            self._secondary_rect = QRect()
            return

        if secondary is None:
            self._primary_rect = rect
            self._secondary_rect = QRect()
            if self._primary_widget is not None:
                self._primary_widget.setGeometry(rect)
            return

        # Dual layout: split the width with a transparent gap.
        prim_r = renderer_for(primary, self._theme)
        sec_r = renderer_for(secondary, self._theme)
        if self._status.expanded:
            prim_w = prim_r.expanded_size.width()
            prim_h = prim_r.expanded_size.height()
        else:
            prim_w = prim_r.compact_size.width()
            prim_h = prim_r.compact_size.height()
        sec_w = sec_r.orb_size.width()
        sec_h = sec_r.orb_size.height()

        prim_y = (rect.height() - prim_h) // 2
        sec_y = (rect.height() - sec_h) // 2

        self._primary_rect = QRect(rect.x(), rect.y() + prim_y, prim_w, prim_h)
        self._secondary_rect = QRect(
            self._primary_rect.right() + DUAL_GAP + 1, rect.y() + sec_y,
            sec_w, sec_h,
        )
        if self._primary_widget is not None:
            self._primary_widget.setGeometry(self._primary_rect)
        if self._secondary_widget is not None:
            self._secondary_widget.setGeometry(self._secondary_rect)

    def resizeEvent(self, event):  # noqa: N802
        self._relayout_children()
        super().resizeEvent(event)

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self._primary_rect.isEmpty():
            self._paint_pill(painter, self._primary_rect, prominent=True)
        if not self._secondary_rect.isEmpty():
            self._paint_pill(painter, self._secondary_rect, prominent=False)

    def _paint_pill(self, painter: QPainter, rect: QRect, *,
                    prominent: bool) -> None:
        radius = min(rect.height() / 2, 24.0)
        path = QPainterPath()
        path.addRoundedRect(rect.toRectF(), radius, radius)
        bg = QColor(self._theme.background)
        if not prominent:
            bg = QColor(bg.red(), bg.green(), bg.blue(),
                        max(180, bg.alpha() - 20))
        painter.fillPath(path, bg)
        # Inner highlight
        edge_path = QPainterPath()
        edge_path.addRoundedRect(rect.toRectF().adjusted(0.5, 0.5, -0.5, -0.5),
                                 radius - 0.5, radius - 0.5)
        pen = QPen(self._theme.edge_highlight)
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(edge_path)
        # Urgency ring for incoming-call / error / battery-low
        ring_color = self._urgency_ring_color(prominent)
        if ring_color is not None:
            ring = QPen(ring_color)
            ring.setWidthF(1.4)
            painter.setPen(ring)
            painter.drawPath(edge_path)

    def _urgency_ring_color(self, prominent: bool) -> QColor | None:
        if not prominent:
            return None
        # The activity that's currently in the prominent slot determines the ring.
        primary, _ = self._effective_slots(self._status)
        if self._status.transient_alert is not None and primary is None:
            primary = self._status.transient_alert
        if primary is None:
            return None
        if primary.kind == ActivityKind.CALL and primary.data.get("state") == "incoming":
            c = self._theme.palette.success
            return QColor(c.red(), c.green(), c.blue(), 130)
        if primary.kind == ActivityKind.ERROR:
            c = self._theme.palette.error
            return QColor(c.red(), c.green(), c.blue(), 130)
        if primary.kind == ActivityKind.BATTERY and primary.data.get("low"):
            c = self._theme.palette.error
            return QColor(c.red(), c.green(), c.blue(), 130)
        return None

    # ------------------------------------------------------------------ input
    def mousePressEvent(self, event):  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        pos = event.position().toPoint()
        if not self._secondary_rect.isEmpty() and self._secondary_rect.contains(pos):
            self.clicked_secondary.emit()
        elif self._primary_rect.contains(pos):
            self.clicked_primary.emit()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.dismissed.emit()
            return
        super().keyPressEvent(event)
