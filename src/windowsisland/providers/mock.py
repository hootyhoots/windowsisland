"""Mock provider that demonstrates every island state.

Drives a scripted timeline of events so the UI can be exercised without
any real Claude Code session attached. Uses a Qt timer when available
(so events arrive on the GUI thread); falls back to a daemon thread
otherwise — mostly useful for headless tests.
"""

from __future__ import annotations

import itertools
import threading
import time
from typing import Iterable

from ..events import EventKind, IslandEvent, Priority
from .base import EventProvider


def _default_script() -> list[tuple[float, IslandEvent]]:
    """A scripted demo loop. (delay_seconds, event)."""
    session = "claude-code · windowsisland"
    return [
        (0.5, IslandEvent(EventKind.SESSION_START, title="Connected",
                          summary="Session ready", session=session)),
        (1.5, IslandEvent(EventKind.LISTENING, title="Listening",
                          session=session)),
        (2.0, IslandEvent(EventKind.TASK_START, title="Refactoring auth module",
                          summary="Updating token validation",
                          tool="Edit", session=session)),
        (3.5, IslandEvent(EventKind.TASK_PROGRESS, title="Editing file",
                          summary="src/auth/token.py",
                          tool="Edit", session=session,
                          payload={"progress": 0.4})),
        (5.0, IslandEvent(EventKind.APPROVAL_REQUEST,
                          title="Run shell command?",
                          summary="pytest tests/auth -q",
                          tool="Bash",
                          session=session,
                          priority=Priority.HIGH,
                          requires_action=True)),
        # Auto-resolve the approval after a few seconds for the demo.
        (10.0, IslandEvent(EventKind.APPROVAL_RESOLVED, title="Approved",
                           summary="pytest tests/auth -q",
                           session=session)),
        (10.5, IslandEvent(EventKind.TASK_PROGRESS, title="Running tests",
                           summary="42 passed in 1.2s",
                           tool="Bash", session=session)),
        (12.0, IslandEvent(EventKind.TASK_COMPLETE, title="All tests passed",
                           summary="42 passed · 0 failed",
                           session=session)),
        (15.0, IslandEvent(EventKind.NOTIFICATION, title="Tip",
                           summary="Press Ctrl+Alt+I to expand",
                           session=session,
                           priority=Priority.LOW)),
        (18.0, IslandEvent(EventKind.TASK_ERROR, title="Build failed",
                           summary="TypeError in cli/main.py:42",
                           session=session,
                           priority=Priority.HIGH)),
        (23.0, IslandEvent(EventKind.LISTENING, title="Idle",
                           session=session)),
    ]


class MockEventProvider(EventProvider):
    def __init__(self, script: Iterable[tuple[float, IslandEvent]] | None = None,
                 loop: bool = True) -> None:
        super().__init__()
        self._script = list(script) if script is not None else _default_script()
        self._loop = loop
        self._thread: threading.Thread | None = None
        self._stop_evt = threading.Event()
        self._qt_timer = None  # set when running under Qt

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._stop_evt.clear()

        # Prefer Qt's event loop if a QApplication exists — keeps everything
        # on the GUI thread without manual marshalling.
        try:
            from PyQt6.QtCore import QCoreApplication, QTimer  # type: ignore
            if QCoreApplication.instance() is not None:
                self._start_qt(QTimer)
                return
        except Exception:
            pass

        self._thread = threading.Thread(target=self._run_thread, daemon=True,
                                        name="MockEventProvider")
        self._thread.start()

    def stop(self) -> None:
        self._started = False
        self._stop_evt.set()
        if self._qt_timer is not None:
            try:
                self._qt_timer.stop()
            except Exception:
                pass
            self._qt_timer = None

    # ------------------------------------------------------------------ qt path
    def _start_qt(self, QTimer) -> None:
        # Walk the script using single-shot timers so each event fires at the
        # right wall time after start.
        for delay, event in self._script:
            QTimer.singleShot(int(delay * 1000), lambda e=event: self._safe_emit(e))
        if self._loop:
            total = max((d for d, _ in self._script), default=0.0) + 2.0
            self._qt_timer = QTimer()
            self._qt_timer.setSingleShot(True)
            self._qt_timer.timeout.connect(self._restart_qt)
            self._qt_timer.start(int(total * 1000))

    def _restart_qt(self) -> None:
        if not self._started:
            return
        try:
            from PyQt6.QtCore import QTimer  # type: ignore
            self._start_qt(QTimer)
        except Exception:
            pass

    def _safe_emit(self, event: IslandEvent) -> None:
        if not self._started:
            return
        # Re-stamp event_id so a looping script doesn't dedup itself away.
        import uuid
        from dataclasses import replace
        self._emit(replace(event, event_id=uuid.uuid4().hex, timestamp=time.time()))

    # ------------------------------------------------------------------ thread path
    def _run_thread(self) -> None:
        while self._started and not self._stop_evt.is_set():
            start = time.monotonic()
            for delay, event in self._script:
                wait = (start + delay) - time.monotonic()
                if wait > 0 and self._stop_evt.wait(wait):
                    return
                if not self._started:
                    return
                self._safe_emit(event)
            if not self._loop:
                return
