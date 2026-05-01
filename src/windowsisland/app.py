"""Application bootstrap.

Glues together the state machine, event queue, provider, window, tray,
and shortcuts. This file deliberately stays thin — almost everything is
implemented in dedicated modules so it's easy to swap pieces.
"""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
from dataclasses import replace
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication

from .config import Settings, default_config_dir
from .events import EventKind, IslandEvent, Priority
from .notifications import EventQueue
from .providers import build_provider
from .providers.base import EventProvider
from .state import IslandState, IslandStatus, StateMachine
from .settings_panel import SettingsDialog
from .tray import TrayIcon
from .ui.theme import Theme
from .window import IslandWindow

log = logging.getLogger(__name__)


# Per-kind defaults for how long a non-sticky card lives on screen.
def _timeout_for(event: IslandEvent, settings: Settings) -> int | None:
    if event.timeout_ms is not None:
        return max(0, int(event.timeout_ms))
    if event.is_sticky:
        return None
    if event.kind == EventKind.TASK_COMPLETE:
        return settings.success_timeout_ms
    if event.kind in (EventKind.NOTIFICATION, EventKind.INFO,
                      EventKind.WARNING, EventKind.LISTENING,
                      EventKind.SESSION_START, EventKind.APPROVAL_RESOLVED):
        return settings.notification_timeout_ms
    return None  # RUNNING etc. stays until the next event replaces it


class Controller(QObject):
    """Owns runtime objects and orchestrates state transitions on the GUI thread."""

    def __init__(self, qt_app: QApplication, settings: Settings,
                 provider_override: str | None = None) -> None:
        super().__init__()
        self._qt = qt_app
        self._settings = settings
        self._theme = Theme(accent_name=settings.accent)
        self._sm = StateMachine(IslandStatus(primary=IslandState.HIDDEN))
        self._queue = EventQueue()
        self._paused = False
        self._muted = not settings.sound_enabled

        self._window = IslandWindow(self._theme, settings)
        self._window.view.approved.connect(self._on_approve)
        self._window.view.denied.connect(self._on_deny)
        self._window.view.dismissed.connect(self._on_dismiss)
        self._window.view.toggle_expand_requested.connect(self._on_toggle_expand)

        self._tray = TrayIcon(self)
        self._tray.toggle_visible.connect(self._on_toggle_window)
        self._tray.open_settings.connect(self._open_settings)
        self._tray.pause_notifications_toggled.connect(self._set_paused)
        self._tray.mute_toggled.connect(self._set_muted)
        self._tray.quit_requested.connect(self._quit)

        # Provider
        provider_name = provider_override or settings.provider
        try:
            kwargs = {}
            if provider_name in ("file", "file_watcher", "filewatcher") and settings.provider_path:
                kwargs["path"] = settings.provider_path
            self._provider: EventProvider = build_provider(provider_name, **kwargs)
        except Exception:
            log.exception("provider build failed; falling back to mock")
            self._provider = build_provider("mock")
        self._provider.subscribe(self._on_provider_event)

        # State -> UI bridge
        self._sm.subscribe(self._on_status_change)
        self._timeout_timer = QTimer(self)
        self._timeout_timer.setSingleShot(True)
        self._timeout_timer.timeout.connect(self._on_card_timeout)

        self._install_shortcuts()

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        self._window.show_initial()
        # Begin in IDLE.
        self._sm.set_primary(IslandState.IDLE, force=True)
        self._provider.start()

    def quit(self) -> None:
        self._quit()

    def _quit(self) -> None:
        try:
            self._provider.stop()
        finally:
            self._qt.quit()

    # ------------------------------------------------------------------ events
    def _on_provider_event(self, event: IslandEvent) -> None:
        if self._paused and not event.is_urgent:
            return
        if not self._queue.push(event):
            return  # duplicate
        self._consume_next()

    def _consume_next(self) -> None:
        # Sticky cards (approval, error) hold the screen until resolved
        # — but a higher-priority event still preempts.
        cur = self._sm.status
        if cur.current_event and cur.current_event.is_sticky:
            top = self._queue.peek()
            if top is None or top.priority <= cur.current_event.priority:
                return
        event = self._queue.pop()
        if event is None:
            return
        if event.kind == EventKind.APPROVAL_RESOLVED:
            self._queue.resolve_sticky(event.payload.get("event_id", ""))
        accepted = self._sm.handle_event(event)
        if not accepted:
            log.debug("rejected transition for %s", event.kind)

    # ------------------------------------------------------------------ status -> UI
    def _on_status_change(self, old: IslandStatus, new: IslandStatus) -> None:
        # Pin on approval if configured.
        if (new.primary == IslandState.NEEDS_APPROVAL
                and self._settings.pin_on_approval
                and not new.pinned):
            self._sm.set_pinned(True)
            return  # the pinned-update will re-fire this handler
        if old.primary == IslandState.NEEDS_APPROVAL and new.primary != IslandState.NEEDS_APPROVAL:
            if new.pinned:
                self._sm.set_pinned(False)
                return

        self._window.apply_status(new)
        self._reschedule_timeout(new)

    def _reschedule_timeout(self, status: IslandStatus) -> None:
        self._timeout_timer.stop()
        if status.pinned or status.expanded:
            return
        ev = status.current_event
        if ev is None:
            return
        ms = _timeout_for(ev, self._settings)
        if ms and ms > 0:
            self._timeout_timer.start(self._settings.scaled_ms(ms))

    def _on_card_timeout(self) -> None:
        # Drop back to ACTIVE/IDLE and try to consume the next queued event.
        self._sm.set_primary(IslandState.ACTIVE, force=True)
        QTimer.singleShot(80, self._consume_next)

    # ------------------------------------------------------------------ user actions
    def _on_approve(self, event_id: str) -> None:
        self._provider.submit_user_action(event_id, "approve")
        self._queue.resolve_sticky(event_id)
        # Synthesize a local resolution event for instant UI feedback.
        ev = IslandEvent(
            kind=EventKind.APPROVAL_RESOLVED,
            title="Approved",
            payload={"event_id": event_id},
            priority=Priority.HIGH,
        )
        self._sm.handle_event(ev)

    def _on_deny(self, event_id: str) -> None:
        self._provider.submit_user_action(event_id, "deny")
        self._queue.resolve_sticky(event_id)
        ev = IslandEvent(
            kind=EventKind.APPROVAL_RESOLVED,
            title="Denied",
            payload={"event_id": event_id},
            priority=Priority.HIGH,
        )
        self._sm.handle_event(ev)

    def _on_dismiss(self) -> None:
        self._sm.set_expanded(False)
        self._sm.set_pinned(False)
        cur = self._sm.status
        if cur.current_event and cur.current_event.is_sticky:
            self._queue.resolve_sticky(cur.current_event.event_id)
        self._sm.set_primary(IslandState.IDLE, force=True)

    def _on_toggle_expand(self) -> None:
        self._sm.set_expanded(not self._sm.status.expanded)

    def _on_toggle_window(self) -> None:
        if self._window.isVisible():
            self._window.hide()
        else:
            self._window.show()
            self._window.recenter(animate=False)

    # ------------------------------------------------------------------ misc
    def _set_paused(self, value: bool) -> None:
        self._paused = bool(value)

    def _set_muted(self, value: bool) -> None:
        self._muted = bool(value)
        self._settings.sound_enabled = not self._muted

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._settings)
        dlg.settings_saved.connect(self._apply_new_settings)
        dlg.exec()

    def _apply_new_settings(self, settings: Settings) -> None:
        self._settings = settings
        self._theme = Theme(accent_name=settings.accent)
        self._window._theme = self._theme
        self._window._settings = settings
        self._window.recenter()
        self._window.apply_status(self._sm.status)

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence(self._settings.shortcut_toggle_expanded),
                  self._window, activated=self._on_toggle_expand)
        QShortcut(QKeySequence(self._settings.shortcut_approve),
                  self._window,
                  activated=lambda: self._approve_via_shortcut())
        QShortcut(QKeySequence(self._settings.shortcut_deny),
                  self._window,
                  activated=lambda: self._deny_via_shortcut())
        QShortcut(QKeySequence("Escape"), self._window,
                  activated=self._on_dismiss)

    def _approve_via_shortcut(self) -> None:
        ev = self._sm.status.current_event
        if ev is not None and self._sm.status.primary == IslandState.NEEDS_APPROVAL:
            self._on_approve(ev.event_id)

    def _deny_via_shortcut(self) -> None:
        ev = self._sm.status.current_event
        if ev is not None and self._sm.status.primary == IslandState.NEEDS_APPROVAL:
            self._on_deny(ev.event_id)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="windowsisland",
                                description="Dynamic-Island-style overlay for Claude Code on Windows.")
    p.add_argument("--provider", choices=["mock", "file", "stdin"],
                   help="Override provider from settings")
    p.add_argument("--config", type=Path, help="Path to settings.json")
    p.add_argument("--reset-config", action="store_true",
                   help="Ignore on-disk settings; use defaults")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args(argv)


def run(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # High-DPI handling: PyQt6 enables this by default, but make it explicit.
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    settings = (Settings() if args.reset_config
                else Settings.load(args.config))

    qt_app = QApplication.instance() or QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    qt_app.setApplicationName("WindowsIsland")
    qt_app.setOrganizationName("WindowsIsland")

    controller = Controller(qt_app, settings, provider_override=args.provider)
    controller.start()

    # Allow Ctrl+C in dev runs.
    signal.signal(signal.SIGINT, lambda *_: controller.quit())
    # SIGINT only delivers between Python instructions — keep one alive.
    timer = QTimer()
    timer.start(250)
    timer.timeout.connect(lambda: None)

    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(run())
