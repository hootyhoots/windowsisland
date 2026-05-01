"""Live Activity model.

A *Live Activity* is persistent, ongoing UI state — a song playing, a
timer counting down, a file transferring. *Transient alerts* are
one-shot cards (battery low, screenshot taken, success confirmation).

Both share the :class:`Activity` dataclass; transient alerts simply have
a finite ``expires_at`` and are routed through ActivityManager's
``transient`` channel rather than a permanent slot.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum, IntEnum
from typing import Any
import time
import uuid


class ActivityKind(str, Enum):
    MEDIA = "media"
    TIMER = "timer"
    TRANSFER = "transfer"
    RECORDING = "recording"
    CALL = "call"
    NAVIGATION = "navigation"
    BATTERY = "battery"
    CONFIRMATION = "confirmation"  # transient
    ERROR = "error"                # transient
    ALERT = "alert"                # transient generic
    GENERIC = "generic"


# Activity kinds that are inherently transient — they shouldn't occupy
# a long-lived primary/secondary slot.
TRANSIENT_KINDS = frozenset({
    ActivityKind.CONFIRMATION, ActivityKind.ERROR, ActivityKind.ALERT,
})


class Priority(IntEnum):
    LOW = 10
    NORMAL = 20
    HIGH = 30      # call-incoming, important transfers
    CRITICAL = 40  # error, battery-critical


# Default base priority by kind (overridable on the Activity).
_DEFAULT_PRIORITY: dict[ActivityKind, Priority] = {
    ActivityKind.MEDIA:        Priority.NORMAL,
    ActivityKind.TIMER:        Priority.NORMAL,
    ActivityKind.TRANSFER:     Priority.NORMAL,
    ActivityKind.RECORDING:    Priority.HIGH,
    ActivityKind.CALL:         Priority.HIGH,
    ActivityKind.NAVIGATION:   Priority.NORMAL,
    ActivityKind.BATTERY:      Priority.HIGH,
    ActivityKind.CONFIRMATION: Priority.LOW,
    ActivityKind.ERROR:        Priority.CRITICAL,
    ActivityKind.ALERT:        Priority.NORMAL,
    ActivityKind.GENERIC:      Priority.LOW,
}


@dataclass
class Activity:
    """Mutable so providers can update progress / elapsed time in place.

    Use :meth:`updated` to get a copy with fresh timestamps without
    mutating the original (handy for tests).
    """

    kind: ActivityKind
    title: str = ""
    subtitle: str = ""
    source: str = ""                  # provider/app name
    activity_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    priority: Priority | None = None
    started_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    expires_at: float | None = None   # absolute wall-clock expiry
    pinned: bool = False
    data: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.priority is None:
            self.priority = _DEFAULT_PRIORITY.get(self.kind, Priority.NORMAL)

    # ------------------------------------------------------------------ flags
    @property
    def is_transient(self) -> bool:
        return self.kind in TRANSIENT_KINDS

    def is_expired(self, now: float | None = None) -> bool:
        if self.expires_at is None:
            return False
        return (now if now is not None else time.time()) >= self.expires_at

    # ------------------------------------------------------------------ helpers
    def updated(self, **changes: Any) -> "Activity":
        """Return a copy with ``updated_at`` refreshed and any changes applied."""
        merged = {**changes, "updated_at": time.time()}
        # ``data`` is special-cased: callers may pass partial data updates.
        if "data" in changes and isinstance(changes["data"], dict):
            new_data = dict(self.data)
            new_data.update(changes["data"])
            merged["data"] = new_data
        return replace(self, **merged)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind.value,
            "title": self.title,
            "subtitle": self.subtitle,
            "source": self.source,
            "activity_id": self.activity_id,
            "priority": int(self.priority) if self.priority is not None else None,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
            "pinned": self.pinned,
            "data": dict(self.data),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Activity":
        kind_raw = raw.get("kind", "generic")
        try:
            kind = ActivityKind(kind_raw)
        except ValueError:
            kind = ActivityKind.GENERIC
        prio_raw = raw.get("priority")
        try:
            priority = Priority(int(prio_raw)) if prio_raw is not None else None
        except (ValueError, KeyError):
            priority = None
        return cls(
            kind=kind,
            title=str(raw.get("title", "")),
            subtitle=str(raw.get("subtitle", "")),
            source=str(raw.get("source", "")),
            activity_id=str(raw.get("activity_id") or uuid.uuid4().hex),
            priority=priority,
            started_at=float(raw.get("started_at", time.time())),
            updated_at=float(raw.get("updated_at", time.time())),
            expires_at=raw.get("expires_at"),
            pinned=bool(raw.get("pinned", False)),
            data=dict(raw.get("data") or {}),
        )


# ---------------------------------------------------------------------------
# Builders for common kinds — make provider code less repetitive.
# ---------------------------------------------------------------------------


def media(*, title: str, artist: str = "", source: str = "",
          duration_s: float = 0.0, elapsed_s: float = 0.0,
          playing: bool = True, **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.MEDIA, title=title, subtitle=artist, source=source,
        data={"artist": artist, "duration_s": duration_s,
              "elapsed_s": elapsed_s, "playing": playing,
              **kw.pop("data", {})},
        **kw,
    )


def timer(*, label: str, total_s: float, remaining_s: float,
          paused: bool = False, source: str = "Timer", **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.TIMER, title=label, source=source,
        data={"total_s": total_s, "remaining_s": remaining_s,
              "paused": paused, **kw.pop("data", {})},
        **kw,
    )


def transfer(*, filename: str, total_bytes: int, transferred_bytes: int,
             direction: str = "download", peer: str = "",
             source: str = "Transfer", **kw: Any) -> Activity:
    progress = (transferred_bytes / total_bytes) if total_bytes else 0.0
    return Activity(
        kind=ActivityKind.TRANSFER, title=filename, subtitle=peer, source=source,
        data={"total_bytes": total_bytes, "transferred_bytes": transferred_bytes,
              "direction": direction, "peer": peer, "progress": progress,
              **kw.pop("data", {})},
        **kw,
    )


def recording(*, elapsed_s: float, level: float = 0.0,
              source: str = "Microphone", **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.RECORDING, title="Recording", source=source,
        data={"elapsed_s": elapsed_s, "level": max(0.0, min(1.0, level)),
              **kw.pop("data", {})},
        **kw,
    )


def call(*, peer: str, state: str = "incoming", muted: bool = False,
         elapsed_s: float = 0.0, source: str = "Call", **kw: Any) -> Activity:
    pri = Priority.HIGH if state in ("incoming", "ongoing") else Priority.NORMAL
    return Activity(
        kind=ActivityKind.CALL, title=peer, subtitle=state.title(), source=source,
        priority=kw.pop("priority", pri),
        data={"state": state, "muted": muted, "elapsed_s": elapsed_s,
              **kw.pop("data", {})},
        **kw,
    )


def navigation(*, next_turn: str, distance_text: str, eta_text: str,
               source: str = "Maps", **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.NAVIGATION, title=next_turn, subtitle=distance_text,
        source=source,
        data={"distance_text": distance_text, "eta_text": eta_text,
              **kw.pop("data", {})},
        **kw,
    )


def battery(*, percent: float, charging: bool = False, low: bool = False,
            source: str = "Battery", **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.BATTERY,
        title=("Charging" if charging else
               "Low battery" if low else "Battery"),
        subtitle=f"{int(percent)}%",
        source=source,
        priority=kw.pop("priority", Priority.HIGH if low else Priority.NORMAL),
        expires_at=kw.pop("expires_at", time.time() + 4.0),
        data={"percent": percent, "charging": charging, "low": low,
              **kw.pop("data", {})},
        **kw,
    )


def confirmation(*, message: str, source: str = "", duration_s: float = 2.5,
                 **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.CONFIRMATION, title=message, source=source,
        expires_at=time.time() + duration_s,
        priority=Priority.LOW,
        data=kw.pop("data", {}),
        **kw,
    )


def error(*, message: str, detail: str = "", source: str = "",
          duration_s: float = 5.0, **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.ERROR, title=message, subtitle=detail, source=source,
        expires_at=time.time() + duration_s,
        priority=Priority.CRITICAL,
        data=kw.pop("data", {}),
        **kw,
    )


def alert(*, message: str, source: str = "", duration_s: float = 3.0,
          **kw: Any) -> Activity:
    return Activity(
        kind=ActivityKind.ALERT, title=message, source=source,
        expires_at=time.time() + duration_s,
        data=kw.pop("data", {}),
        **kw,
    )
