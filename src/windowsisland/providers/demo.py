"""DemoProvider — drives a realistic flow exercising every activity kind.

The demo is intentionally script-driven (not random) so the visual
behavior is the same on every launch and easy to record/screenshot.
Designed to clearly show:

  * idle → single compact → expanded → collapse
  * dual-compact (primary capsule + secondary orb)
  * focus swap between two simultaneous activities
  * transient overlays (confirmation, battery alert)
  * a "call" activity with answer/decline-style buttons
"""

from __future__ import annotations

import logging
import time
import uuid

from PyQt6.QtCore import QObject, QTimer

from ..activity import (
    Activity,
    alert,
    battery,
    call,
    confirmation,
    media,
    navigation,
    recording,
    timer,
    transfer,
)
from .base import EventProvider

log = logging.getLogger(__name__)


# (delay_ms_after_previous, callable -> Activity | None, activity_id_key)
# A callable returning None means "remove this id".
def _build_script() -> list[tuple[int, str, str | None, callable]]:  # noqa: E501
    """Each step: (delay_ms, op, slot_key, factory).

    op:
      - "upsert": call factory(state) -> Activity, push to manager
      - "remove": pop slot_key
      - "alert":  call factory(state) -> Activity, push as transient
    """
    script: list[tuple[int, str, str | None, callable]] = []

    def add_upsert(delay, key, factory):
        script.append((delay, "upsert", key, factory))

    def add_remove(delay, key):
        script.append((delay, "remove", key, None))

    def add_alert(delay, factory):
        script.append((delay, "alert", None, factory))

    # 1) Music starts.
    add_upsert(500, "music", lambda s: media(
        activity_id=s["music"],
        title="Strawberry Swing", artist="Coldplay",
        source="Music",
        duration_s=255, elapsed_s=12, playing=True,
    ))
    # 2) A few seconds in, song progresses.
    for delta in (3, 5, 7, 9):
        add_upsert(2000, "music", lambda s, d=delta: media(
            activity_id=s["music"],
            title="Strawberry Swing", artist="Coldplay",
            source="Music",
            duration_s=255, elapsed_s=12 + d, playing=True,
        ))

    # 3) A file transfer starts — now we have two live activities (dual_compact).
    add_upsert(1500, "transfer", lambda s: transfer(
        activity_id=s["transfer"],
        filename="presentation.zip",
        total_bytes=128 * 1024 * 1024,
        transferred_bytes=4 * 1024 * 1024,
        direction="receive",
        peer="Lena's MacBook",
        source="Nearby Share",
    ))
    # transfer progress
    for done in (16, 40, 72, 104, 128):
        add_upsert(1200, "transfer", lambda s, d=done: transfer(
            activity_id=s["transfer"],
            filename="presentation.zip",
            total_bytes=128 * 1024 * 1024,
            transferred_bytes=d * 1024 * 1024,
            direction="receive",
            peer="Lena's MacBook",
            source="Nearby Share",
        ))
    # transfer completes -> confirmation alert + remove
    add_alert(800, lambda s: confirmation(
        message="Received presentation.zip", source="Nearby Share"))
    add_remove(200, "transfer")

    # 4) Now solo music again. After a moment, an incoming call arrives,
    # demoting music to secondary slot and pushing the call to primary.
    add_upsert(2500, "call", lambda s: call(
        activity_id=s["call"], peer="Marco Rossi",
        state="incoming", source="Phone Link",
    ))
    # User "answers" after 4s (simulated) → call goes to ongoing
    add_upsert(4000, "call", lambda s: call(
        activity_id=s["call"], peer="Marco Rossi",
        state="ongoing", source="Phone Link", elapsed_s=0,
    ))
    for elapsed in (5, 14, 27, 41):
        add_upsert(3500, "call", lambda s, e=elapsed: call(
            activity_id=s["call"], peer="Marco Rossi",
            state="ongoing", source="Phone Link", elapsed_s=e,
        ))
    add_remove(1500, "call")

    # 5) Voice recording starts; navigation joins as secondary.
    add_upsert(1500, "recording", lambda s: recording(
        activity_id=s["recording"], elapsed_s=0, level=0.4,
        source="Voice Memos",
    ))
    add_upsert(2000, "navigation", lambda s: navigation(
        activity_id=s["navigation"],
        next_turn="Turn right onto Oak St",
        distance_text="200 m",
        eta_text="6 min",
        source="Maps",
    ))
    for sec, lvl, dist in (
        (8, 0.6, "120 m"), (15, 0.5, "Now"), (22, 0.4, "Continue 1.2 km"),
        (30, 0.7, "Continue 1.0 km"),
    ):
        add_upsert(2500, "recording", lambda s, e=sec, l=lvl: recording(
            activity_id=s["recording"], elapsed_s=e, level=l,
            source="Voice Memos",
        ))
        add_upsert(0, "navigation", lambda s, d=dist: navigation(
            activity_id=s["navigation"],
            next_turn="Turn right onto Oak St",
            distance_text=d, eta_text="5 min",
            source="Maps",
        ))
    add_remove(1500, "recording")
    add_remove(800, "navigation")

    # 6) Battery low alert + charging plugged in shortly after.
    add_alert(1200, lambda s: battery(percent=18, charging=False, low=True,
                                      source="Power"))
    add_alert(3500, lambda s: battery(percent=18, charging=True,
                                      source="Power"))

    # 7) A short timer demo so users see the timer renderer.
    add_upsert(2000, "timer", lambda s: timer(
        activity_id=s["timer"], label="Tea",
        total_s=15, remaining_s=15, source="Timer",
    ))
    for left in (12, 9, 6, 3, 1):
        add_upsert(2500, "timer", lambda s, r=left: timer(
            activity_id=s["timer"], label="Tea",
            total_s=15, remaining_s=r, source="Timer",
        ))
    add_remove(1500, "timer")
    add_alert(50, lambda s: confirmation(message="Timer · Tea done",
                                         source="Timer"))

    # 8) A quick tip to try clicking the secondary orb.
    add_alert(2500, lambda s: alert(
        message="Tip: click the orb to switch focus",
        source="Tip", duration_s=3.5,
    ))

    return script


class DemoProvider(EventProvider):
    name = "demo"

    def __init__(self, *, loop: bool = True) -> None:
        super().__init__()
        self._loop = loop
        self._holder = QObject()
        self._step_idx: int = 0
        self._slot_ids: dict[str, str] = {}
        self._script = _build_script()

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        QTimer.singleShot(300, self._next_step)

    def stop(self) -> None:
        self._started = False

    # ------------------------------------------------------------------ run
    def _ensure_id(self, key: str) -> str:
        if key not in self._slot_ids:
            self._slot_ids[key] = uuid.uuid4().hex
        return self._slot_ids[key]

    def _next_step(self) -> None:
        if not self._started:
            return
        if self._step_idx >= len(self._script):
            if not self._loop:
                return
            self._step_idx = 0
            self._slot_ids.clear()
            QTimer.singleShot(2000, self._next_step)
            return

        delay_ms, op, key, factory = self._script[self._step_idx]
        self._step_idx += 1

        def run() -> None:
            try:
                if op == "upsert" and key is not None and factory is not None:
                    self._ensure_id(key)
                    state_view = dict(self._slot_ids)
                    activity = factory(state_view)
                    if activity is not None:
                        self._emit_upsert(activity)
                elif op == "remove" and key is not None:
                    aid = self._slot_ids.pop(key, None)
                    if aid:
                        self._emit_remove(aid)
                elif op == "alert" and factory is not None:
                    state_view = dict(self._slot_ids)
                    self._emit_upsert(factory(state_view))
            except Exception:
                log.exception("demo step failed (op=%s key=%s)", op, key)
            # Hand control back to _next_step; it'll consume the next
            # step's own delay. Double-scheduling here would compound delays.
            QTimer.singleShot(0, self._next_step)

        QTimer.singleShot(delay_ms, run)
