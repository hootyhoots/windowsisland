"""Stdin provider — accepts JSONL activity ops piped in from a parent process.

Each line follows the same schema as :class:`FileWatcherProvider`:

  ``{"op": "upsert", "activity": {...}}``
  ``{"op": "remove", "activity_id": "..."}``
"""

from __future__ import annotations

import json
import logging
import sys
import threading

from ..activity import Activity
from .base import EventProvider

log = logging.getLogger(__name__)


class StdinProvider(EventProvider):
    name = "stdin"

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
                op = data.get("op", "upsert")
                if op == "remove":
                    aid = str(data.get("activity_id") or "")
                    if aid:
                        self._emit_remove(aid)
                    continue
                body = data.get("activity") if "activity" in data else data
                if not isinstance(body, dict):
                    continue
                try:
                    self._emit_upsert(Activity.from_dict(body))
                except Exception:
                    log.exception("could not build activity from %r", body)
        except Exception:
            log.exception("stdin provider terminated")
