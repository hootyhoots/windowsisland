"""The host window that floats the island at the top of the screen.

Properties:
  * Frameless, translucent, always-on-top, no taskbar entry.
  * Animates its own geometry whenever the island view's desired size
    changes — this is what produces the smooth "morph" feel.
  * Knows how to centre itself on a chosen monitor and survive monitor
    or DPI changes.
"""

from __future__ import annotations

import logging
from typing import Callable

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
)
from PyQt6.QtGui import QGuiApplication, QScreen
from PyQt6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget

from ..animations import make_geom
from ..config import Settings
from ..state import IslandState, IslandStatus
from ..ui.island_view import IslandView
from ..ui.theme import Theme
from . import win_utils

log = logging.getLogger(__name__)


# Padding inside the window so the drop shadow has room to breathe.
SHADOW_PAD = 24


class IslandWindow(QWidget):

    def __init__(self, theme: Theme, settings: Settings,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._theme = theme
        self._settings = settings
        self._geom_anim: QPropertyAnimation | None = None
        self._click_through_active = False
        self._user_dragging = False
        self._drag_offset = QPoint()

        self.setObjectName("IslandWindow")
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.BypassWindowManagerHint
        )
        # BypassWindowManagerHint helps on Linux dev machines (no WM
        # decorations); harmless on Windows.
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._view = IslandView(theme, parent=self)

        # Soft drop shadow on the host widget. The shadow is painted by
        # Qt around our pill (which we paint ourselves) — looks elevated
        # without ever showing window chrome.
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(34)
        shadow.setOffset(0, 6)
        from PyQt6.QtGui import QColor
        shadow.setColor(QColor(0, 0, 0, 170))
        self._view.setGraphicsEffect(shadow)

        # Listen for screen geometry changes so the island reflows.
        app = QGuiApplication.instance()
        if app is not None:
            app.screenAdded.connect(lambda *_: self.recenter())
            app.screenRemoved.connect(lambda *_: self.recenter())
            for screen in app.screens():
                screen.geometryChanged.connect(lambda *_: self.recenter())
                screen.availableGeometryChanged.connect(lambda *_: self.recenter())

    # ------------------------------------------------------------------ public API
    @property
    def view(self) -> IslandView:
        return self._view

    def show_initial(self) -> None:
        """First show — sized for idle, centred at the top of the monitor."""
        idle = IslandStatus(primary=IslandState.IDLE)
        size = self._view.desired_size(idle)
        self.resize(size.width() + SHADOW_PAD * 2,
                    size.height() + SHADOW_PAD * 2)
        self.recenter(animate=False)
        self.show()
        # Apply Windows chrome after the HWND exists.
        try:
            hwnd = int(self.winId())
            win_utils.apply_windows_chrome(hwnd, click_through=False, acrylic=True)
        except Exception:
            log.exception("apply_windows_chrome failed")

    def apply_status(self, status: IslandStatus) -> None:
        """Animate to the geometry desired by the current status."""
        size = self._view.desired_size(status)
        target = self._target_rect_for(size)
        self._animate_to(target, status=status)
        # Click-through only when truly idle and configured.
        want_ct = (
            self._settings.click_through_when_idle
            and status.primary == IslandState.IDLE
            and not status.expanded
            and not status.pinned
        )
        self._set_click_through(want_ct)
        self._view.apply_status(
            status,
            swap_ms=self._settings.scaled_ms(self._theme.swap_ms),
            reduced_motion=self._settings.reduced_motion,
        )

    def recenter(self, *, animate: bool = True) -> None:
        """Move the window so the island is centred at the top of its monitor."""
        screen = self._target_screen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        size = self.size()
        x = avail.x() + (avail.width() - size.width()) // 2
        y = avail.y() + self._settings.top_offset - SHADOW_PAD + SHADOW_PAD
        # ^ the +/- SHADOW_PAD cancel — kept for clarity; net is avail.y + offset.
        target = QRect(x, y, size.width(), size.height())
        if animate:
            self._animate_geometry(target)
        else:
            self.setGeometry(target)
        self._layout_view()

    # ------------------------------------------------------------------ helpers
    def _target_screen(self) -> QScreen | None:
        screens = QGuiApplication.screens()
        if not screens:
            return QGuiApplication.primaryScreen()
        idx = max(0, min(self._settings.monitor_index, len(screens) - 1))
        return screens[idx]

    def _target_rect_for(self, content_size: QSize) -> QRect:
        screen = self._target_screen()
        if screen is None:
            return self.geometry()
        avail = screen.availableGeometry()
        scale = max(0.5, min(self._settings.width_scale, 2.0))
        w = int(content_size.width() * scale) + SHADOW_PAD * 2
        h = content_size.height() + SHADOW_PAD * 2
        x = avail.x() + (avail.width() - w) // 2
        y = avail.y() + self._settings.top_offset
        return QRect(x, y, w, h)

    def _animate_to(self, target: QRect, *, status: IslandStatus) -> None:
        # Pick easing/duration based on whether we're growing or shrinking.
        cur = self.geometry()
        growing = target.width() > cur.width() or target.height() > cur.height()
        ms = (self._theme.expand_ms if growing else self._theme.collapse_ms)
        ms = self._settings.scaled_ms(ms)
        curve = (QEasingCurve.Type.OutBack if growing
                 else QEasingCurve.Type.OutCubic)
        self._animate_geometry(target, duration_ms=ms, curve=curve,
                               overshoot=1.04 if growing else 1.0)

    def _animate_geometry(self, target: QRect, *, duration_ms: int = 280,
                          curve=QEasingCurve.Type.OutCubic,
                          overshoot: float = 1.0) -> None:
        # Stop only if the previous animation's C++ peer is still alive —
        # DeletionPolicy.DeleteWhenStopped can have already collected it.
        prev = self._geom_anim
        if prev is not None:
            try:
                prev.stop()
            except RuntimeError:
                pass
        self._geom_anim = None

        anim = make_geom(self, target, duration=duration_ms, curve=curve,
                         overshoot=overshoot)
        anim.valueChanged.connect(lambda _v: self._layout_view())

        def _cleanup() -> None:
            self._layout_view()
            # Drop our reference so the next call won't poke a dead object.
            if self._geom_anim is anim:
                self._geom_anim = None

        anim.finished.connect(_cleanup)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
        self._geom_anim = anim

    def _layout_view(self) -> None:
        # Inset by SHADOW_PAD so the painted pill leaves room for the drop shadow.
        rect = self.rect().adjusted(SHADOW_PAD, SHADOW_PAD,
                                    -SHADOW_PAD, -SHADOW_PAD)
        self._view.setGeometry(rect)

    def resizeEvent(self, event):  # noqa: N802
        self._layout_view()
        super().resizeEvent(event)

    # ------------------------------------------------------------------ click-through
    def _set_click_through(self, value: bool) -> None:
        if value == self._click_through_active:
            return
        self._click_through_active = value
        try:
            hwnd = int(self.winId())
            win_utils.set_click_through(hwnd, value)
        except Exception:
            log.exception("set_click_through failed")

    # ------------------------------------------------------------------ drag to reposition
    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.MouseButton.RightButton:
            # Right-click context handled by the app-level tray menu.
            event.ignore()
            return
        super().mousePressEvent(event)

    def changeEvent(self, event):  # noqa: N802
        if event.type() == QEvent.Type.WindowStateChange:
            # If something tries to minimise us, undo it — this is an overlay.
            self.setWindowState(Qt.WindowState.WindowNoState)
        super().changeEvent(event)
