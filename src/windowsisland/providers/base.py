"""Provider abstraction.

A provider is the only thing that talks to a real-world signal source —
media session, timer scheduler, file transfer queue, etc. It pushes
:class:`~windowsisland.activity.Activity` updates into a callback.

Providers must be cheap to construct and safe to start/stop multiple
times. They run on whichever thread they choose; downstream callbacks
are responsible for marshalling onto the GUI thread.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Callable

from ..activity import Activity

log = logging.getLogger(__name__)

ActivityCallback = Callable[[Activity], None]
RemoveCallback = Callable[[str], None]


class EventProvider(ABC):
    """Base class for all live-activity sources."""

    name: str = "provider"

    def __init__(self) -> None:
        self._on_upsert: list[ActivityCallback] = []
        self._on_remove: list[RemoveCallback] = []
        self._started: bool = False

    # ------------------------------------------------------------------ subs
    def on_upsert(self, cb: ActivityCallback) -> None:
        self._on_upsert.append(cb)

    def on_remove(self, cb: RemoveCallback) -> None:
        self._on_remove.append(cb)

    def _emit_upsert(self, activity: Activity) -> None:
        for cb in list(self._on_upsert):
            try:
                cb(activity)
            except Exception:
                log.exception("upsert subscriber raised")

    def _emit_remove(self, activity_id: str) -> None:
        for cb in list(self._on_remove):
            try:
                cb(activity_id)
            except Exception:
                log.exception("remove subscriber raised")

    # ------------------------------------------------------------------ lifecycle
    @property
    def started(self) -> bool:
        return self._started

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...

    # ------------------------------------------------------------------ user actions
    def submit_user_action(self, activity_id: str, action: str,
                           **kwargs) -> None:
        """Hook for the UI to act on a live activity (pause, end, ...)."""
