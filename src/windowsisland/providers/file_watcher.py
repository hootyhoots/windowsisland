"""Append-only JSONL file watcher provider.

Each line in the watched file is a JSON object describing an activity
operation. Three shapes are accepted:

  ``{"op": "upsert", "activity": {...}}``  — add/update an activity
  ``{"op": "remove", "activity_id": "..."}`` — remove an activity
  ``{...}`` (no ``op`` key)                — interpreted as ``upsert``
                                             with the object as the
                                             activity itself.

Default path is ``~/.windowsisland/activities.jsonl``. User actions
(answer/decline a call, pause a timer, ...) are written to a sibling
``actions.jsonl`` so producers can react.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

from ..activity import Activity
from .base import EventProvider

log = logging.getLogger(__name__)


class FileWatcherProvider(EventProvider):
    name = "file_watcher"

    def __init__(self, path: str | os.PathLike[str] | None = None,
                 poll_ms: int = 250) -> None:
        super().__init__()
        self._path = (Path(path) if path
                      else Path.home() / ".windowsisland" / "activities.jsonl")
        self._actions_path = self._path.with_name("actions.jsonl")
        self._poll = max(0.05, poll_ms / 1000.0)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._pos = 0
        self._head_sig: bytes | None = None

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._stop.clear()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if self._path.exists():
            self._pos = self._path.stat().st_size
            self._head_sig = self._compute_head_sig()
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="FileWatcherProvider")
        self._thread.start()

    def stop(self) -> None:
        self._started = False
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

    # ------------------------------------------------------------------ user actions
    def submit_user_action(self, activity_id: str, action: str, **kwargs) -> None:
        record: dict[str, Any] = {
            "activity_id": activity_id,
            "action": action,
            "timestamp": time.time(),
            **kwargs,
        }
        try:
            self._actions_path.parent.mkdir(parents=True, exist_ok=True)
            with self._actions_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        except OSError:
            log.exception("could not write user action to %s", self._actions_path)

    # ------------------------------------------------------------------ internals
    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._drain()
            except Exception:
                log.exception("file watcher iteration failed")
            self._stop.wait(self._poll)

    def _drain(self) -> None:
        if not self._path.exists():
            return
        size = self._path.stat().st_size
        head_sig = self._compute_head_sig()
        rotated = (
            size < self._pos
            or (self._head_sig is not None and head_sig != self._head_sig)
        )
        if rotated:
            self._pos = 0
        self._head_sig = head_sig
        if size == self._pos:
            return
        with self._path.open("r", encoding="utf-8", errors="replace") as f:
            f.seek(self._pos)
            for line in f:
                line = line.strip()
                if line:
                    self._handle_line(line)
            self._pos = f.tell()

    def _compute_head_sig(self) -> bytes:
        try:
            with self._path.open("rb") as f:
                return f.read(256)
        except OSError:
            return b""

    def _handle_line(self, line: str) -> None:
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            log.warning("skipping malformed line: %r", line[:120])
            return
        if not isinstance(data, dict):
            return
        op = data.get("op", "upsert")
        if op == "remove":
            aid = str(data.get("activity_id") or "")
            if aid:
                self._emit_remove(aid)
            return
        body = data.get("activity") if "activity" in data else data
        if not isinstance(body, dict):
            return
        try:
            activity = Activity.from_dict(body)
        except Exception:
            log.exception("could not build activity from %r", body)
            return
        self._emit_upsert(activity)
