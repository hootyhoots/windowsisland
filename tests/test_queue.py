from windowsisland.events import EventKind, IslandEvent, Priority
from windowsisland.notifications import EventQueue


def _ev(kind=EventKind.INFO, **kw):
    return IslandEvent(kind=kind, **kw)


def test_fifo_within_priority():
    q = EventQueue()
    q.push(_ev(title="a"))
    q.push(_ev(title="b"))
    q.push(_ev(title="c"))
    assert q.pop().title == "a"
    assert q.pop().title == "b"
    assert q.pop().title == "c"
    assert q.pop() is None


def test_high_priority_pops_first():
    q = EventQueue()
    q.push(_ev(title="low", priority=Priority.LOW))
    q.push(_ev(title="normal"))
    q.push(_ev(title="high", priority=Priority.HIGH))
    assert q.pop().title == "high"
    assert q.pop().title == "normal"
    assert q.pop().title == "low"


def test_dedup_by_event_id():
    q = EventQueue()
    e = _ev(title="x")
    assert q.push(e)
    assert not q.push(e)
    assert len(q) == 1


def test_sticky_retention_and_resolve():
    q = EventQueue()
    sticky = _ev(kind=EventKind.APPROVAL_REQUEST, requires_action=True,
                 title="approve me")
    q.push(sticky)
    popped = q.pop()
    assert popped is sticky
    assert sticky in q.active_sticky()
    assert q.resolve_sticky(sticky.event_id)
    assert sticky not in q.active_sticky()


def test_capacity_drops_oldest_low_priority():
    q = EventQueue(max_size=3)
    q.push(_ev(title="lo1", priority=Priority.LOW))
    q.push(_ev(title="lo2", priority=Priority.LOW))
    q.push(_ev(title="hi1", priority=Priority.HIGH))
    q.push(_ev(title="hi2", priority=Priority.HIGH))  # forces a drop
    titles = []
    while True:
        e = q.pop()
        if e is None:
            break
        titles.append(e.title)
    assert "lo1" not in titles  # oldest low-priority dropped
    assert "hi1" in titles
    assert "hi2" in titles
