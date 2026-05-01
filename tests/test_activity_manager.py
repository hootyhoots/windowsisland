import time

from windowsisland.activity import (
    Activity,
    ActivityKind,
    Priority,
    alert,
    battery,
    call,
    confirmation,
    media,
    timer,
    transfer,
)
from windowsisland.activity_manager import ActivityManager, IslandStatus


def test_idle_when_empty():
    m = ActivityManager()
    assert m.status.discrete == "idle"
    assert m.status.primary is None
    assert m.status.secondary is None


def test_single_compact_after_one_upsert():
    m = ActivityManager()
    m.upsert(media(title="Song"))
    assert m.status.discrete == "single_compact"
    assert m.status.primary is not None
    assert m.status.secondary is None


def test_dual_compact_with_priority_ordering():
    m = ActivityManager()
    m.upsert(media(title="Song", activity_id="m"))
    time.sleep(0.001)  # ensure later updated_at
    m.upsert(call(peer="Marco", activity_id="c"))  # HIGH priority
    assert m.status.discrete == "dual_compact"
    # call (HIGH) should be primary; media (NORMAL) secondary
    assert m.status.primary.activity_id == "c"
    assert m.status.secondary.activity_id == "m"


def test_focus_swap():
    m = ActivityManager()
    m.upsert(media(title="Song", activity_id="m"))
    m.upsert(timer(label="Tea", total_s=60, remaining_s=60, activity_id="t"))
    m.set_expanded(True)
    m.set_focus("primary")
    assert m.status.discrete == "dual_focused_primary"
    m.toggle_focus()
    assert m.status.discrete == "dual_focused_secondary"


def test_focus_falls_back_when_secondary_disappears():
    m = ActivityManager()
    m.upsert(media(title="A", activity_id="a"))
    m.upsert(media(title="B", activity_id="b"))
    m.set_focus("secondary")
    m.remove("b")  # one of the two — focus should fall back
    assert m.status.focus == "primary"


def test_transient_alert_overlays_idle():
    m = ActivityManager()
    m.push_alert(confirmation(message="Done", duration_s=5))
    assert m.status.discrete == "alert_transient"
    assert m.status.transient_alert is not None


def test_transient_routed_via_upsert_too():
    """Calling upsert with a transient kind should still route to alerts."""
    m = ActivityManager()
    m.upsert(confirmation(message="Done", duration_s=5))
    assert m.status.discrete == "alert_transient"
    assert m.status.primary is None


def test_tick_expires_stale_transients():
    m = ActivityManager()
    m.push_alert(confirmation(message="Quick", duration_s=0.0))
    m.tick()
    assert m.status.transient_alert is None


def test_tick_expires_stale_persistents():
    m = ActivityManager()
    a = battery(percent=80)  # default 4s expiry from helper
    a.expires_at = time.time() - 1
    m.upsert(a)
    m.tick()
    assert m.status.primary is None


def test_pinned_activities_take_priority():
    m = ActivityManager()
    m.upsert(media(title="Song", activity_id="m"))
    pinned = call(peer="Pinned", activity_id="p", priority=Priority.NORMAL)
    pinned.pinned = True
    m.upsert(pinned)
    assert m.status.primary.activity_id == "p"


def test_update_patches_existing_activity():
    m = ActivityManager()
    a = transfer(filename="f.zip", total_bytes=100, transferred_bytes=10,
                 direction="receive", peer="A", activity_id="x")
    m.upsert(a)
    assert m.update("x", data={"transferred_bytes": 50})
    assert m.status.primary.data["transferred_bytes"] == 50


def test_status_listener_called_on_change():
    m = ActivityManager()
    seen: list[tuple[str, str]] = []
    m.subscribe(lambda old, new: seen.append((old.discrete, new.discrete)))
    m.upsert(media(title="S"))
    assert seen[-1] == ("idle", "single_compact")


def test_remove_returns_false_for_unknown_id():
    m = ActivityManager()
    assert not m.remove("nope")
