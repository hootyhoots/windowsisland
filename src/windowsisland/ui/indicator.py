"""A small live-status indicator dot with subtle pulsing animation.

The dot's colour reflects the current primary state. When the state is
``RUNNING`` or ``NEEDS_APPROVAL``, the dot pulses (alpha + radius)
softly. Pulsing pauses in reduced-motion mode.
"""

from __future__ import annotations

from PyQt6.QtCore import QPropertyAnimation, QSize, Qt, pyqtProperty
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QWidget

from ..state import IslandState
from .theme import Theme


class StatusDot(QWidget):
    """An 8 px dot, animatable in colour and 'pulse' magnitude."""

    def __init__(self, theme: Theme, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._color = QColor(theme.text_dim)
        self._pulse: float = 0.0  # 0..1
        self._pulse_anim: QPropertyAnimation | None = None
        self.setFixedSize(QSize(14, 14))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    # ------------------------------------------------------------------ props
    def get_color(self) -> QColor:
        return self._color

    def set_color(self, c: QColor) -> None:
        self._color = c
        self.update()

    color = pyqtProperty(QColor, fget=get_color, fset=set_color)

    def get_pulse(self) -> float:
        return self._pulse

    def set_pulse(self, v: float) -> None:
        self._pulse = max(0.0, min(1.0, float(v)))
        self.update()

    pulse = pyqtProperty(float, fget=get_pulse, fset=set_pulse)

    # ------------------------------------------------------------------ public
    def apply_state(self, state: IslandState, *, reduced_motion: bool) -> None:
        pal = self._theme.palette
        target = self._theme.text_dim
        animate = False
        if state == IslandState.IDLE:
            target = self._theme.text_dim
        elif state == IslandState.ACTIVE:
            target = pal.active
        elif state == IslandState.RUNNING:
            target = pal.running
            animate = True
        elif state == IslandState.NEEDS_APPROVAL:
            target = pal.waiting
            animate = True
        elif state == IslandState.SUCCESS:
            target = pal.success
        elif state == IslandState.ERROR:
            target = pal.error
        elif state == IslandState.NOTIFICATION:
            target = pal.active

        self.set_color(QColor(target))

        if self._pulse_anim is not None:
            self._pulse_anim.stop()
            self._pulse_anim = None

        if animate and not reduced_motion:
            anim = QPropertyAnimation(self, b"pulse")
            anim.setDuration(self._theme.pulse_ms)
            anim.setStartValue(0.0)
            anim.setKeyValueAt(0.5, 1.0)
            anim.setEndValue(0.0)
            anim.setLoopCount(-1)
            anim.start()
            self._pulse_anim = anim
        else:
            self.set_pulse(0.0)

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Halo grows with pulse.
        cx, cy = self.width() / 2, self.height() / 2
        base_r = 3.5
        halo_r = base_r + 4.0 * self._pulse
        halo = QColor(self._color)
        halo.setAlpha(int(80 * (1 - self._pulse * 0.7)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(int(cx - halo_r), int(cy - halo_r),
                            int(halo_r * 2), int(halo_r * 2))
        painter.setBrush(self._color)
        painter.drawEllipse(int(cx - base_r), int(cy - base_r),
                            int(base_r * 2), int(base_r * 2))
