"""File-watcher parsing logic, exercised without actually running the thread."""

import json

from windowsisland.events import EventKind
from windowsisland.providers.file_watcher import FileWatcherProvider


def test_drains_appended_lines(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text("", encoding="utf-8")
    provider = FileWatcherProvider(path=log)
    seen = []
    provider.subscribe(seen.append)

    # Manually start the watch position at end-of-file like start() does.
    provider._pos = log.stat().st_size
    provider._head_sig = provider._compute_head_sig()

    # Append two events plus one malformed line.
    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": "task_start", "title": "Build"}) + "\n")
        f.write("garbage\n")
        f.write(json.dumps({"kind": "task_complete", "title": "Done"}) + "\n")

    provider._drain()
    kinds = [e.kind for e in seen]
    assert kinds == [EventKind.TASK_START, EventKind.TASK_COMPLETE]


def test_resets_on_truncate(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps({"kind": "info", "title": "first"}) + "\n",
                   encoding="utf-8")
    p = FileWatcherProvider(path=log)
    p._pos = log.stat().st_size
    p._head_sig = p._compute_head_sig()

    # Truncate-and-replace simulates rotation.
    log.write_text(json.dumps({"kind": "info", "title": "second"}) + "\n",
                   encoding="utf-8")

    seen = []
    p.subscribe(seen.append)
    p._drain()
    assert [e.title for e in seen] == ["second"]


def test_user_action_writes_jsonl(tmp_path):
    log = tmp_path / "events.jsonl"
    p = FileWatcherProvider(path=log)
    p.submit_user_action("evt-1", "approve")
    actions = (tmp_path / "island_actions.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(actions) == 1
    record = json.loads(actions[0])
    assert record["event_id"] == "evt-1"
    assert record["action"] == "approve"
