"""Stdin provider — useful when launched from a Claude Code hook script
that pipes JSONL events.

Each line of stdin is parsed into an :class:`IslandEvent` and emitted.
"""

from __future__ import annotations

import json
import logging
import sys
import threading

from ..events import IslandEvent
from .base import EventProvider

log = logging.getLogger(__name__)


class StdinProvider(EventProvider):
    def __init__(self, stream=None) -> None:
        super().__init__()
        self._stream = stream or sys.stdin
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="StdinProvider")
        self._thread.start()

    def stop(self) -> None:
        self._started = False
        # Can't really interrupt a blocking read on stdin without closing it;
        # daemon thread dies with the process.

    def _run(self) -> None:
        try:
            for raw in self._stream:
                if not self._started:
                    return
                line = raw.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    log.warning("malformed stdin line dropped")
                    continue
                if not isinstance(data, dict):
                    continue
                try:
                    self._emit(IslandEvent.from_dict(data))
                except Exception:
                    log.exception("stdin event build failed")
        except Exception:
            log.exception("stdin provider terminated")
