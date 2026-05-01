from windowsisland.events import EventKind, IslandEvent, Priority
from windowsisland.state import IslandState, IslandStatus, StateMachine


def test_initial_state_is_hidden():
    sm = StateMachine()
    assert sm.status.primary == IslandState.HIDDEN


def test_idle_to_running_transition():
    sm = StateMachine(IslandStatus(primary=IslandState.IDLE))
    assert sm.set_primary(IslandState.RUNNING)
    assert sm.status.primary == IslandState.RUNNING


def test_invalid_transition_rejected():
    sm = StateMachine(IslandStatus(primary=IslandState.HIDDEN))
    # HIDDEN can only go to IDLE.
    assert not sm.set_primary(IslandState.RUNNING)
    assert sm.rejected_transitions == 1
    assert sm.status.primary == IslandState.HIDDEN


def test_force_overrides_rejection():
    sm = StateMachine(IslandStatus(primary=IslandState.HIDDEN))
    assert sm.set_primary(IslandState.RUNNING, force=True)
    assert sm.status.primary == IslandState.RUNNING


def test_handle_event_maps_kinds_to_states():
    sm = StateMachine(IslandStatus(primary=IslandState.IDLE))
    sm.handle_event(IslandEvent(kind=EventKind.TASK_START))
    assert sm.status.primary == IslandState.RUNNING

    sm.handle_event(IslandEvent(kind=EventKind.TASK_COMPLETE))
    assert sm.status.primary == IslandState.SUCCESS


def test_approval_preempts_running():
    sm = StateMachine(IslandStatus(primary=IslandState.RUNNING))
    sm.handle_event(IslandEvent(kind=EventKind.APPROVAL_REQUEST,
                                priority=Priority.HIGH,
                                requires_action=True))
    assert sm.status.primary == IslandState.NEEDS_APPROVAL
    assert sm.status.current_event is not None


def test_subscribe_fires_on_change():
    sm = StateMachine(IslandStatus(primary=IslandState.IDLE))
    log = []
    sm.subscribe(lambda old, new: log.append((old.primary, new.primary)))
    sm.set_primary(IslandState.ACTIVE)
    sm.set_primary(IslandState.RUNNING)
    assert log == [(IslandState.IDLE, IslandState.ACTIVE),
                   (IslandState.ACTIVE, IslandState.RUNNING)]


def test_expanded_and_pinned_are_orthogonal():
    sm = StateMachine(IslandStatus(primary=IslandState.IDLE))
    sm.set_expanded(True)
    sm.set_pinned(True)
    assert sm.status.expanded
    assert sm.status.pinned
    assert sm.status.primary == IslandState.IDLE
