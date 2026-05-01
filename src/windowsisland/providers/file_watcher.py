"""Append-only JSONL file watcher provider.

Wire it up by pointing it at a file (default
``~/.claude/island_events.jsonl``) and have a Claude Code hook append a
JSON object per line. Each line is parsed into an :class:`IslandEvent`.

A user-action callback writes resolutions to a sibling
``island_actions.jsonl`` file so the hook can pick them up.

Implementation deliberately avoids ``watchdog`` to keep the dep list
slim — a 250 ms tail-poll is plenty for human-rate event streams.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

from ..events import IslandEvent
from .base import EventProvider

log = logging.getLogger(__name__)


class FileWatcherProvider(EventProvider):
    def __init__(self, path: str | os.PathLike[str] | None = None,
                 poll_ms: int = 250) -> None:
        super().__init__()
        self._path = Path(path) if path else (Path.home() / ".claude" / "island_events.jsonl")
        self._actions_path = self._path.with_name("island_actions.jsonl")
        self._poll = max(0.05, poll_ms / 1000.0)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._pos = 0  # byte offset
        # Hash of the file's first chunk — when this changes we know the
        # file was rotated/rewritten even if the new size happens to match.
        self._head_sig: bytes | None = None

    # ------------------------------------------------------------------ lifecycle
    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._stop.clear()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Start at end-of-file so we don't replay history on launch.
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

    # ------------------------------------------------------------------ submit
    def submit_user_action(self, event_id: str, action: str) -> None:
        record: dict[str, Any] = {
            "event_id": event_id,
            "action": action,
            "timestamp": time.time(),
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
        """Read up to the first 256 bytes of the file as a rotation fingerprint."""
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
        try:
            event = IslandEvent.from_dict(data)
        except Exception:
            log.exception("could not build event from %r", data)
            return
        self._emit(event)
