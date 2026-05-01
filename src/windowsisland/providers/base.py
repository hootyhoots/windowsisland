"""Provider abstraction.

A provider is the *only* thing that knows how to talk to Claude Code (or
the mock). It emits :class:`~windowsisland.events.IslandEvent` objects to
its subscribers and otherwise has no UI dependencies.

Subscribers register a callback via :meth:`subscribe`. The provider is
responsible for making sure events are delivered on the GUI thread; the
default implementation defers that to :class:`QtEventBridge` when Qt is
available, and otherwise calls subscribers synchronously.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable

from ..events import IslandEvent

EventCallback = Callable[[IslandEvent], None]


class EventProvider(ABC):
    """Abstract base for all event sources."""

    def __init__(self) -> None:
        self._subscribers: list[EventCallback] = []
        self._started: bool = False

    # ------------------------------------------------------------------ subs
    def subscribe(self, callback: EventCallback) -> Callable[[], None]:
        self._subscribers.append(callback)
        def _unsubscribe() -> None:
            try:
                self._subscribers.remove(callback)
            except ValueError:
                pass
        return _unsubscribe

    def _emit(self, event: IslandEvent) -> None:
        for cb in list(self._subscribers):
            try:
                cb(event)
            except Exception:  # noqa: BLE001 - never let one bad sub kill the rest
                import logging
                logging.getLogger(__name__).exception("subscriber raised")

    # ------------------------------------------------------------------ lifecycle
    @property
    def started(self) -> bool:
        return self._started

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    # ------------------------------------------------------------------ user actions
    def submit_user_action(self, event_id: str, action: str) -> None:
        """Hook for the UI to send an action back to the source.

        Default is a no-op; concrete providers may override (e.g. write
        an approval result to a file Claude Code is watching).
        """
