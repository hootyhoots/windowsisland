import json

from windowsisland.config import Settings


def test_defaults_round_trip(tmp_path):
    s = Settings()
    path = tmp_path / "settings.json"
    s.save(path)
    loaded = Settings.load(path)
    assert loaded == s


def test_load_missing_file_returns_defaults(tmp_path):
    s = Settings.load(tmp_path / "does_not_exist.json")
    assert s == Settings()


def test_load_malformed_returns_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{ not json", encoding="utf-8")
    assert Settings.load(path) == Settings()


def test_unknown_keys_are_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"top_offset": 12, "future_field": "hello"}),
                    encoding="utf-8")
    s = Settings.load(path)
    assert s.top_offset == 12


def test_scaled_ms_respects_reduced_motion():
    s = Settings(reduced_motion=True)
    assert s.scaled_ms(400) <= 100


def test_scaled_ms_respects_speed():
    fast = Settings(animation_speed=2.0).scaled_ms(400)
    slow = Settings(animation_speed=0.5).scaled_ms(400)
    assert fast < slow
