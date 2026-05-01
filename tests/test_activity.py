import time

from windowsisland.activity import (
    Activity,
    ActivityKind,
    Priority,
    battery,
    call,
    confirmation,
    media,
    timer,
    transfer,
)


def test_activity_default_priority_per_kind():
    assert media(title="x").priority == Priority.NORMAL
    assert call(peer="x").priority == Priority.HIGH
    assert battery(percent=10, low=True).priority == Priority.HIGH
    assert confirmation(message="ok").priority == Priority.LOW


def test_activity_dict_round_trip():
    a = transfer(filename="f.zip", total_bytes=1000, transferred_bytes=250,
                 direction="receive", peer="A", source="Nearby")
    rebuilt = Activity.from_dict(a.to_dict())
    assert rebuilt.kind == ActivityKind.TRANSFER
    assert rebuilt.title == "f.zip"
    assert rebuilt.data["transferred_bytes"] == 250
    assert rebuilt.data["progress"] == 0.25


def test_activity_from_dict_tolerates_unknown_kind():
    a = Activity.from_dict({"kind": "totally_made_up", "title": "x"})
    assert a.kind == ActivityKind.GENERIC


def test_is_transient():
    assert confirmation(message="x").is_transient
    assert not media(title="x").is_transient


def test_expires_at_check():
    a = confirmation(message="ok", duration_s=0.0)
    # duration_s=0 means expires_at == now → expired immediately
    assert a.is_expired(time.time() + 0.001)


def test_updated_returns_copy_with_data_merge():
    t = timer(label="Tea", total_s=60, remaining_s=60)
    later = t.updated(data={"remaining_s": 50})
    assert later.data["remaining_s"] == 50
    assert later.data["total_s"] == 60       # untouched
    assert t.data["remaining_s"] == 60       # original unchanged
    assert later.updated_at >= t.updated_at
