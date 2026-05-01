"""File-watcher parsing logic, exercised without actually running the thread."""

import json

from windowsisland.activity import ActivityKind
from windowsisland.providers.file_watcher import FileWatcherProvider


def test_drains_appended_lines(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text("", encoding="utf-8")
    provider = FileWatcherProvider(path=log)
    upserted = []
    removed = []
    provider.on_upsert(upserted.append)
    provider.on_remove(removed.append)

    provider._pos = log.stat().st_size
    provider._head_sig = provider._compute_head_sig()

    with log.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": "media", "title": "Song"}) + "\n")
        f.write("garbage\n")
        f.write(json.dumps({"op": "upsert",
                            "activity": {"kind": "timer", "title": "Tea"}}) + "\n")
        f.write(json.dumps({"op": "remove", "activity_id": "abc"}) + "\n")

    provider._drain()
    assert [a.kind for a in upserted] == [ActivityKind.MEDIA, ActivityKind.TIMER]
    assert removed == ["abc"]


def test_resets_on_truncate(tmp_path):
    log = tmp_path / "events.jsonl"
    log.write_text(json.dumps({"kind": "media", "title": "first"}) + "\n",
                   encoding="utf-8")
    p = FileWatcherProvider(path=log)
    p._pos = log.stat().st_size
    p._head_sig = p._compute_head_sig()

    log.write_text(json.dumps({"kind": "media", "title": "second"}) + "\n",
                   encoding="utf-8")

    seen = []
    p.on_upsert(seen.append)
    p._drain()
    assert [a.title for a in seen] == ["second"]


def test_user_action_writes_jsonl(tmp_path):
    log = tmp_path / "events.jsonl"
    p = FileWatcherProvider(path=log)
    p.submit_user_action("activity-1", "answer")
    actions = (tmp_path / "actions.jsonl").read_text(encoding="utf-8").strip().splitlines()
    record = json.loads(actions[0])
    assert record["activity_id"] == "activity-1"
    assert record["action"] == "answer"
