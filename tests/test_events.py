from windowsisland.events import EventKind, IslandEvent, Priority


def test_event_dict_roundtrip():
    ev = IslandEvent(
        kind=EventKind.APPROVAL_REQUEST,
        title="Run tests?",
        summary="pytest -q",
        tool="Bash",
        priority=Priority.HIGH,
        requires_action=True,
    )
    data = ev.to_dict()
    rebuilt = IslandEvent.from_dict(data)
    assert rebuilt.kind == ev.kind
    assert rebuilt.priority == ev.priority
    assert rebuilt.title == ev.title
    assert rebuilt.tool == ev.tool
    assert rebuilt.requires_action is True


def test_event_from_dict_tolerates_unknown_kind():
    ev = IslandEvent.from_dict({"kind": "totally_unknown", "title": "x"})
    assert ev.kind == EventKind.INFO
    assert ev.title == "x"


def test_event_from_dict_handles_int_priority():
    ev = IslandEvent.from_dict({"kind": "info", "priority": int(Priority.CRITICAL)})
    assert ev.priority == Priority.CRITICAL


def test_event_sticky_and_urgent():
    approval = IslandEvent(kind=EventKind.APPROVAL_REQUEST, requires_action=True)
    assert approval.is_sticky and approval.is_urgent

    info = IslandEvent(kind=EventKind.INFO)
    assert not info.is_sticky and not info.is_urgent

    high_info = IslandEvent(kind=EventKind.INFO, priority=Priority.HIGH)
    assert high_info.is_urgent
