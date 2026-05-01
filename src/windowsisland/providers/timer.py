"""TimerProvider — internal countdown timer source.

Users can spawn a timer via :meth:`start_timer`; the provider keeps it
ticking and emits Activity updates on a 1-second cadence. When the
timer hits zero it pushes a confirmation alert.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

from PyQt6.QtCore import QObject, QTimer

from ..activity import Activity, ActivityKind, confirmation, timer
from .base import EventProvider


@dataclass
class _TimerEntry:
    activity_id: str
    label: str
    total_s: float
    started_at: float
    paused_at: float | None = None  # wall time when paused
    elapsed_when_paused: float = 0.0


class TimerProvider(EventProvider):
    name = "timer"

    def __init__(self) -> None:
        super().__init__()
        self._timers: dict[str, _TimerEntry] = {}
        self._tick: QTimer | None = None
        self._holder = QObject()

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._tick = QTimer(self._holder)
        self._tick.setInterval(1000)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start()

    def stop(self) -> None:
        self._started = False
        if self._tick is not None:
            self._tick.stop()
            self._tick = None
        for entry in list(self._timers.values()):
            self._emit_remove(entry.activity_id)
        self._timers.clear()

    # ------------------------------------------------------------------ public
    def start_timer(self, *, label: str, seconds: float) -> str:
        aid = uuid.uuid4().hex
        self._timers[aid] = _TimerEntry(
            activity_id=aid, label=label, total_s=seconds,
            started_at=time.time(),
        )
        self._emit_state(aid)
        return aid

    def pause_timer(self, activity_id: str) -> None:
        entry = self._timers.get(activity_id)
        if entry is None or entry.paused_at is not None:
            return
        entry.paused_at = time.time()
        entry.elapsed_when_paused = entry.paused_at - entry.started_at
        self._emit_state(activity_id)

    def resume_timer(self, activity_id: str) -> None:
        entry = self._timers.get(activity_id)
        if entry is None or entry.paused_at is None:
            return
        # Shift started_at forward so remaining stays correct.
        entry.started_at = time.time() - entry.elapsed_when_paused
        entry.paused_at = None
        self._emit_state(activity_id)

    def cancel_timer(self, activity_id: str) -> None:
        if activity_id in self._timers:
            del self._timers[activity_id]
            self._emit_remove(activity_id)

    def submit_user_action(self, activity_id: str, action: str, **kwargs) -> None:
        if action == "pause":
            self.pause_timer(activity_id)
        elif action == "resume":
            self.resume_timer(activity_id)
        elif action == "cancel":
            self.cancel_timer(activity_id)

    # ------------------------------------------------------------------ tick
    def _on_tick(self) -> None:
        now = time.time()
        finished: list[str] = []
        for aid, entry in self._timers.items():
            if entry.paused_at is not None:
                self._emit_state(aid)
                continue
            elapsed = now - entry.started_at
            if elapsed >= entry.total_s:
                finished.append(aid)
            else:
                self._emit_state(aid)
        for aid in finished:
            entry = self._timers.pop(aid)
            self._emit_remove(aid)
            self._emit_upsert(confirmation(
                message=f"Timer · {entry.label} done",
                source="Timer", duration_s=4.0,
            ))

    def _emit_state(self, activity_id: str) -> None:
        entry = self._timers.get(activity_id)
        if entry is None:
            return
        if entry.paused_at is not None:
            remaining = entry.total_s - entry.elapsed_when_paused
            paused = True
        else:
            remaining = max(0.0, entry.total_s - (time.time() - entry.started_at))
            paused = False
        self._emit_upsert(timer(
            activity_id=activity_id,
            label=entry.label,
            total_s=entry.total_s,
            remaining_s=remaining,
            paused=paused,
            source="Timer",
        ))
