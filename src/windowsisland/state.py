"""Island state machine.

The island has two orthogonal axes:
  * ``primary``  — what kind of card is showing (idle, running, approval, ...)
  * ``modifiers`` — booleans for cross-cutting concerns (expanded, pinned).

Transitions are intentional: callers ask for a transition via
:meth:`StateMachine.transition` or by feeding an event to
:meth:`StateMachine.handle_event`. Invalid transitions are rejected and
recorded so the UI can stay consistent.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Callable

from .events import EventKind, IslandEvent


class IslandState(str, Enum):
    HIDDEN = "hidden"
    IDLE = "idle"
    ACTIVE = "active"          # listening / connected, no task running
    RUNNING = "running"
    NEEDS_APPROVAL = "needs_approval"
    SUCCESS = "success"
    ERROR = "error"
    NOTIFICATION = "notification"  # transient info card


# Allowed primary-state transitions. Approval and error can interrupt anything.
_ALLOWED: dict[IslandState, frozenset[IslandState]] = {
    IslandState.HIDDEN:         frozenset({IslandState.IDLE}),
    IslandState.IDLE:           frozenset({s for s in IslandState if s is not IslandState.IDLE}),
    IslandState.ACTIVE:         frozenset({s for s in IslandState if s is not IslandState.ACTIVE}),
    IslandState.RUNNING:        frozenset({IslandState.IDLE, IslandState.ACTIVE,
                                           IslandState.SUCCESS, IslandState.ERROR,
                                           IslandState.NEEDS_APPROVAL,
                                           IslandState.NOTIFICATION, IslandState.HIDDEN}),
    IslandState.NEEDS_APPROVAL: frozenset({IslandState.IDLE, IslandState.ACTIVE,
                                           IslandState.RUNNING, IslandState.SUCCESS,
                                           IslandState.ERROR, IslandState.HIDDEN}),
    IslandState.SUCCESS:        frozenset({IslandState.IDLE, IslandState.ACTIVE,
                                           IslandState.RUNNING, IslandState.NEEDS_APPROVAL,
                                           IslandState.ERROR, IslandState.NOTIFICATION,
                                           IslandState.HIDDEN}),
    IslandState.ERROR:          frozenset({IslandState.IDLE, IslandState.ACTIVE,
                                           IslandState.RUNNING, IslandState.NEEDS_APPROVAL,
                                           IslandState.SUCCESS, IslandState.NOTIFICATION,
                                           IslandState.HIDDEN}),
    IslandState.NOTIFICATION:   frozenset({s for s in IslandState if s is not IslandState.NOTIFICATION}),
}


@dataclass(frozen=True)
class IslandStatus:
    """Full snapshot of what the island should be showing."""

    primary: IslandState = IslandState.HIDDEN
    expanded: bool = False
    pinned: bool = False
    settings_open: bool = False
    current_event: IslandEvent | None = None

    def with_primary(self, primary: IslandState) -> "IslandStatus":
        return replace(self, primary=primary)


# kind -> target primary state (for default mapping)
_EVENT_TO_STATE: dict[EventKind, IslandState] = {
    EventKind.SESSION_START:     IslandState.ACTIVE,
    EventKind.SESSION_END:       IslandState.IDLE,
    EventKind.LISTENING:         IslandState.ACTIVE,
    EventKind.TASK_START:        IslandState.RUNNING,
    EventKind.TASK_PROGRESS:     IslandState.RUNNING,
    EventKind.TASK_COMPLETE:     IslandState.SUCCESS,
    EventKind.TASK_ERROR:        IslandState.ERROR,
    EventKind.APPROVAL_REQUEST:  IslandState.NEEDS_APPROVAL,
    EventKind.APPROVAL_RESOLVED: IslandState.ACTIVE,
    EventKind.NOTIFICATION:      IslandState.NOTIFICATION,
    EventKind.WARNING:           IslandState.NOTIFICATION,
    EventKind.INFO:              IslandState.NOTIFICATION,
    EventKind.HEARTBEAT:         IslandState.IDLE,
}


Listener = Callable[[IslandStatus, IslandStatus], None]


class StateMachine:
    """Owns the current :class:`IslandStatus` and brokers transitions."""

    def __init__(self, initial: IslandStatus | None = None) -> None:
        self._status = initial or IslandStatus()
        self._listeners: list[Listener] = []
        self.rejected_transitions: int = 0  # observability for tests

    @property
    def status(self) -> IslandStatus:
        return self._status

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        self._listeners.append(listener)
        def _unsubscribe() -> None:
            try:
                self._listeners.remove(listener)
            except ValueError:
                pass
        return _unsubscribe

    # -- core transition primitive --------------------------------------------------
    def transition(self, new: IslandStatus, *, force: bool = False) -> bool:
        """Apply a new status. Returns True if accepted."""
        old = self._status
        if old == new:
            return True
        if not force and new.primary not in _ALLOWED.get(old.primary, frozenset()):
            self.rejected_transitions += 1
            return False
        self._status = new
        for listener in list(self._listeners):
            listener(old, new)
        return True

    def set_primary(self, primary: IslandState, *, force: bool = False,
                    event: IslandEvent | None = None) -> bool:
        return self.transition(replace(self._status,
                                       primary=primary,
                                       current_event=event), force=force)

    def set_expanded(self, expanded: bool) -> None:
        self.transition(replace(self._status, expanded=expanded), force=True)

    def set_pinned(self, pinned: bool) -> None:
        self.transition(replace(self._status, pinned=pinned), force=True)

    def open_settings(self, open_: bool) -> None:
        self.transition(replace(self._status, settings_open=open_), force=True)

    # -- event-driven entry point ---------------------------------------------------
    def handle_event(self, event: IslandEvent) -> bool:
        """Translate an event into a state transition.

        Approval requests forcibly preempt other states (including pinned ones).
        """
        target = _EVENT_TO_STATE.get(event.kind, IslandState.NOTIFICATION)
        force = event.is_urgent or event.kind == EventKind.APPROVAL_REQUEST
        new_status = replace(self._status, primary=target, current_event=event)
        return self.transition(new_status, force=force)

    # -- helpers --------------------------------------------------------------------
    def reset_to_idle(self) -> None:
        self.transition(IslandStatus(primary=IslandState.IDLE), force=True)
