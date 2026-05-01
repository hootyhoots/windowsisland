"""Priority queue for incoming events.

Design goals:
  * Higher priority preempts lower priority.
  * Within the same priority, ordering is arrival order (FIFO).
  * Sticky events (approval / error) are held until explicitly resolved.
  * Duplicate events (same `event_id`) are suppressed — a noisy provider
    can't flood the UI.
  * Pure logic — no Qt — so it's straightforward to test.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Iterable

from ..events import IslandEvent, Priority


@dataclass
class _Slot:
    event: IslandEvent
    seq: int


class EventQueue:
    """Bounded priority FIFO with deduplication and sticky retention."""

    def __init__(self, max_size: int = 256) -> None:
        self._max_size = max_size
        # Separate deques per priority bucket keep ordering O(1).
        self._buckets: dict[Priority, deque[_Slot]] = {p: deque() for p in Priority}
        self._seen: set[str] = set()
        self._sticky: list[IslandEvent] = []
        self._seq = 0

    # ------------------------------------------------------------------ enqueue
    def push(self, event: IslandEvent) -> bool:
        """Add an event. Returns False if it was a duplicate."""
        if event.event_id in self._seen:
            return False
        self._seen.add(event.event_id)
        self._seq += 1
        self._buckets[event.priority].append(_Slot(event, self._seq))
        # Trim oldest from lowest non-empty bucket if over capacity.
        while self.size() > self._max_size:
            for p in sorted(Priority):
                if self._buckets[p]:
                    drop = self._buckets[p].popleft()
                    self._seen.discard(drop.event.event_id)
                    break
        return True

    def extend(self, events: Iterable[IslandEvent]) -> None:
        for e in events:
            self.push(e)

    # ------------------------------------------------------------------ pop
    def pop(self) -> IslandEvent | None:
        """Remove and return the highest-priority oldest event."""
        for p in sorted(Priority, reverse=True):
            bucket = self._buckets[p]
            if bucket:
                slot = bucket.popleft()
                if slot.event.is_sticky:
                    self._sticky.append(slot.event)
                return slot.event
        return None

    def peek(self) -> IslandEvent | None:
        for p in sorted(Priority, reverse=True):
            bucket = self._buckets[p]
            if bucket:
                return bucket[0].event
        return None

    # ------------------------------------------------------------------ sticky
    def active_sticky(self) -> list[IslandEvent]:
        return list(self._sticky)

    def resolve_sticky(self, event_id: str) -> bool:
        for i, e in enumerate(self._sticky):
            if e.event_id == event_id:
                self._sticky.pop(i)
                self._seen.discard(event_id)
                return True
        return False

    def clear_sticky(self) -> None:
        for e in self._sticky:
            self._seen.discard(e.event_id)
        self._sticky.clear()

    # ------------------------------------------------------------------ misc
    def size(self) -> int:
        return sum(len(b) for b in self._buckets.values())

    def __len__(self) -> int:
        return self.size()

    def clear(self) -> None:
        for b in self._buckets.values():
            b.clear()
        self._seen.clear()
        self._sticky.clear()
