"""ActivityManager — owns live activities and computes the visible status.

The manager is the single source of truth for what the island should
show. It keeps:
  * a dict of *persistent* live activities keyed by activity_id, and
  * a queue of *transient* alerts (battery, success, error pop-ups).

Slot selection rule:
  * The two highest-priority persistent activities take ``primary`` and
    ``secondary``. Within the same priority, more-recently-updated wins.
  * If a transient alert is showing, it overlays the slots — it does
    not displace them — and clears after its expiry.

Pure-Python (no Qt). Notifications happen via plain callbacks; the
controller wires those to Qt signals.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field, replace
from typing import Callable, Iterable, Literal

from .activity import Activity, ActivityKind, Priority, TRANSIENT_KINDS

log = logging.getLogger(__name__)


Focus = Literal["primary", "secondary"]


@dataclass(frozen=True)
class IslandStatus:
    """Snapshot consumed by the UI. Fully derived from activity state."""

    primary: Activity | None = None
    secondary: Activity | None = None
    transient_alert: Activity | None = None
    focus: Focus = "primary"
    expanded: bool = False
    pinned: bool = False
    settings_open: bool = False

    # --- derived discrete state, useful for tests / logging --------------
    @property
    def discrete(self) -> str:
        if self.transient_alert is not None and self.primary is None:
            return "alert_transient"
        if self.primary is None:
            return "idle"
        if self.secondary is None:
            return "single_expanded" if self.expanded else "single_compact"
        # dual
        if not self.expanded:
            return "dual_compact"
        return ("dual_focused_primary" if self.focus == "primary"
                else "dual_focused_secondary")

    @property
    def focused_activity(self) -> Activity | None:
        if self.focus == "secondary" and self.secondary is not None:
            return self.secondary
        return self.primary


StatusListener = Callable[[IslandStatus, IslandStatus], None]


class ActivityManager:

    def __init__(self) -> None:
        self._activities: dict[str, Activity] = {}
        self._transient: list[Activity] = []  # ordered by arrival
        self._status = IslandStatus()
        self._listeners: list[StatusListener] = []
        self._focus: Focus = "primary"
        self._expanded: bool = False
        self._pinned: bool = False
        self._settings_open: bool = False

    # ------------------------------------------------------------------ subs
    def subscribe(self, listener: StatusListener) -> Callable[[], None]:
        self._listeners.append(listener)
        def _unsubscribe() -> None:
            try:
                self._listeners.remove(listener)
            except ValueError:
                pass
        return _unsubscribe

    @property
    def status(self) -> IslandStatus:
        return self._status

    # ------------------------------------------------------------------ persistent activities
    def upsert(self, activity: Activity) -> None:
        """Add or replace a persistent live activity.

        Transient kinds (confirmation, error, alert) are routed to
        :meth:`push_alert` instead.
        """
        if activity.kind in TRANSIENT_KINDS:
            self.push_alert(activity)
            return
        self._activities[activity.activity_id] = activity
        self._recompute()

    def update(self, activity_id: str, **changes) -> bool:
        """Patch an existing activity in place."""
        cur = self._activities.get(activity_id)
        if cur is None:
            return False
        self._activities[activity_id] = cur.updated(**changes)
        self._recompute()
        return True

    def remove(self, activity_id: str) -> bool:
        if activity_id in self._activities:
            del self._activities[activity_id]
            # If the focus was on a now-vanished slot, fall back to primary.
            self._recompute()
            return True
        return False

    def clear(self) -> None:
        self._activities.clear()
        self._transient.clear()
        self._recompute()

    # ------------------------------------------------------------------ transient alerts
    def push_alert(self, alert: Activity) -> None:
        if alert.expires_at is None:
            alert = replace(alert, expires_at=time.time() + 3.0)
        self._transient.append(alert)
        self._recompute()

    # ------------------------------------------------------------------ user controls
    def set_focus(self, focus: Focus) -> None:
        self._focus = focus
        self._recompute()

    def toggle_focus(self) -> None:
        self._focus = "secondary" if self._focus == "primary" else "primary"
        self._recompute()

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self._recompute()

    def set_pinned(self, pinned: bool) -> None:
        self._pinned = bool(pinned)
        self._recompute()

    def set_settings_open(self, value: bool) -> None:
        self._settings_open = bool(value)
        self._recompute()

    # ------------------------------------------------------------------ tick
    def tick(self) -> None:
        """Expire stale activities/alerts. Call regularly from the GUI thread."""
        now = time.time()
        expired_ids = [a.activity_id for a in self._activities.values()
                       if a.is_expired(now)]
        for aid in expired_ids:
            self._activities.pop(aid, None)
        self._transient = [a for a in self._transient if not a.is_expired(now)]
        self._recompute()

    # ------------------------------------------------------------------ derivation
    def _select_slots(self) -> tuple[Activity | None, Activity | None]:
        if not self._activities:
            return None, None
        # Sort: pinned first, then priority desc, then updated_at desc.
        ordered = sorted(
            self._activities.values(),
            key=lambda a: (
                0 if a.pinned else 1,
                -int(a.priority or Priority.NORMAL),
                -a.updated_at,
            ),
        )
        primary = ordered[0]
        secondary = ordered[1] if len(ordered) > 1 else None
        return primary, secondary

    def _recompute(self) -> None:
        primary, secondary = self._select_slots()
        # Focus integrity: if focus says "secondary" but there isn't one,
        # silently fall back so the UI never shows a phantom slot.
        focus: Focus = self._focus
        if focus == "secondary" and secondary is None:
            focus = "primary"

        # Transient alert = newest unexpired one.
        now = time.time()
        live_alerts = [a for a in self._transient if not a.is_expired(now)]
        transient = live_alerts[-1] if live_alerts else None

        new_status = IslandStatus(
            primary=primary,
            secondary=secondary,
            transient_alert=transient,
            focus=focus,
            expanded=self._expanded,
            pinned=self._pinned,
            settings_open=self._settings_open,
        )
        if new_status != self._status:
            old, self._status = self._status, new_status
            for listener in list(self._listeners):
                try:
                    listener(old, new_status)
                except Exception:
                    log.exception("status listener raised")

    # ------------------------------------------------------------------ introspection
    def all_activities(self) -> list[Activity]:
        return list(self._activities.values())

    def __len__(self) -> int:
        return len(self._activities)
