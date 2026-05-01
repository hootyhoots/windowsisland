"""Event schema for island events.

Providers emit `IslandEvent`s; the state machine maps them to UI states.
This module is pure data — no Qt, no I/O — so it can be unit tested freely.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Any
import time
import uuid


class EventKind(str, Enum):
    """Categories of events surfaced by Claude Code or the host shell."""

    SESSION_START = "session_start"
    SESSION_END = "session_end"
    LISTENING = "listening"
    TASK_START = "task_start"
    TASK_PROGRESS = "task_progress"
    TASK_COMPLETE = "task_complete"
    TASK_ERROR = "task_error"
    APPROVAL_REQUEST = "approval_request"
    APPROVAL_RESOLVED = "approval_resolved"
    NOTIFICATION = "notification"
    WARNING = "warning"
    INFO = "info"
    HEARTBEAT = "heartbeat"


class Priority(IntEnum):
    """Higher priority events preempt the queue."""

    LOW = 10
    NORMAL = 20
    HIGH = 30
    CRITICAL = 40


# Events that must remain visible until the user (or a resolution event)
# clears them.
STICKY_KINDS = frozenset({EventKind.APPROVAL_REQUEST, EventKind.TASK_ERROR})

# Events that should cause the island to become visually prominent.
URGENT_KINDS = frozenset({EventKind.APPROVAL_REQUEST, EventKind.TASK_ERROR})


@dataclass(frozen=True)
class IslandEvent:
    """A single event delivered to the island.

    Frozen so it's safe to share across threads / queues. Use
    `dataclasses.replace` for derivative events.
    """

    kind: EventKind
    title: str = ""
    summary: str = ""
    session: str = ""
    tool: str = ""
    priority: Priority = Priority.NORMAL
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    requires_action: bool = False
    timeout_ms: int | None = None  # None = use default per kind

    @property
    def is_sticky(self) -> bool:
        return self.kind in STICKY_KINDS or self.requires_action

    @property
    def is_urgent(self) -> bool:
        return self.kind in URGENT_KINDS or self.priority >= Priority.HIGH

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IslandEvent":
        """Build an event from a JSON-decoded dict, tolerant of unknown keys."""
        kind_raw = data.get("kind") or data.get("type") or "info"
        try:
            kind = EventKind(kind_raw)
        except ValueError:
            kind = EventKind.INFO

        prio_raw = data.get("priority", "NORMAL")
        if isinstance(prio_raw, str):
            try:
                priority = Priority[prio_raw.upper()]
            except KeyError:
                priority = Priority.NORMAL
        elif isinstance(prio_raw, int):
            priority = Priority(prio_raw) if prio_raw in Priority._value2member_map_ else Priority.NORMAL
        else:
            priority = Priority.NORMAL

        return cls(
            kind=kind,
            title=str(data.get("title", "")),
            summary=str(data.get("summary", "")),
            session=str(data.get("session", "")),
            tool=str(data.get("tool", "")),
            priority=priority,
            payload=dict(data.get("payload") or {}),
            timestamp=float(data.get("timestamp", time.time())),
            event_id=str(data.get("event_id") or data.get("id") or uuid.uuid4().hex),
            requires_action=bool(data.get("requires_action", False)),
            timeout_ms=data.get("timeout_ms"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "title": self.title,
            "summary": self.summary,
            "session": self.session,
            "tool": self.tool,
            "priority": self.priority.name,
            "payload": dict(self.payload),
            "timestamp": self.timestamp,
            "event_id": self.event_id,
            "requires_action": self.requires_action,
            "timeout_ms": self.timeout_ms,
        }
