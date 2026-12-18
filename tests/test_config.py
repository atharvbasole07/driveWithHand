import json
import sys

import pytest

import gesturedrive.config as config_mod
from gesturedrive.config import (
    Binding,
    ConfigError,
    Profile,
    Settings,
    list_profiles,
    resolve_profile_path,
)


def test_default_settings_load():
    s = Settings.load()
    assert s.stable_frames >= 1


def test_unknown_setting_rejected(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"bogus": 1}))
    with pytest.raises(ConfigError):
        Settings.load(f)


def test_bad_confidence_rejected(tmp_path):
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"detection_confidence": 5}))
    with pytest.raises(ConfigError):
        Settings.load(f)


@pytest.mark.parametrize("name", list_profiles())
def test_shipped_profiles_are_valid(name):
    prof = Profile.load(resolve_profile_path(name))
    assert prof.bindings or prof.mode == "mouse"


def test_profile_rejects_bad_mode(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"name": "x", "bindings": {"FIST": {"key": "a", "mode": "mash"}}}))
    with pytest.raises(ConfigError):
        Profile.load(f)


def test_profile_rejects_unknown_gesture(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"name": "x", "bindings": {"WAVE": {"key": "a"}}}))
    with pytest.raises(ConfigError):
        Profile.load(f)


def test_missing_profile():
    with pytest.raises(ConfigError):
        resolve_profile_path("does_not_exist")


def test_profile_rejects_unknown_key(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"name": "x", "bindings": {"FIST": {"key": "not_a_real_key"}}}))
    with pytest.raises(ConfigError, match="Unknown key"):
        Profile.load(f)


def test_profile_normalizes_key_case(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"name": "x", "bindings": {"FIST": {"key": "ESC", "mode": "tap"}}}))
    profile = Profile.load(f)
    assert profile.bindings["FIST"].key == "esc"


def test_non_dict_json_rejected(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text(json.dumps([1, 2, 3]))
    with pytest.raises(ConfigError, match="JSON object"):
        Settings.load(f)
    with pytest.raises(ConfigError, match="JSON object"):
        Profile.load(f)


@pytest.mark.parametrize(
    "payload",
    [
        {"camera_index": -1},
        {"frame_width": 0},
        {"frame_height": -480},
        {"stable_frames": True},
        {"detection_confidence": "0.5"},
        {"mirror": "yes"},
        {"global_hotkey": "   "},
        {"global_hotkey": 123},
        {"mouse_smoothing": 0.0},
        {"mouse_sensitivity": -1.0},
        {"pinch_threshold": 1.5},
        {"drag_threshold_ms": -10},
    ],
)
def test_settings_rejects_invalid_types_and_bounds(tmp_path, payload):
    f = tmp_path / "s.json"
    f.write_text(json.dumps(payload))
    with pytest.raises(ConfigError):
        Settings.load(f)


def test_profile_rejects_malformed_binding_spec(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"name": "x", "bindings": {"FIST": "right"}}))
    with pytest.raises(ConfigError):
        Profile.load(f)


def test_frozen_meipass_root_resolution(tmp_path, monkeypatch):
    bundle = tmp_path / "bundle"
    (bundle / "config").mkdir(parents=True)
    (bundle / "profiles").mkdir(parents=True)
    (bundle / "config" / "default.json").write_text(json.dumps({"stable_frames": 4}))
    (bundle / "profiles" / "frozen_test.json").write_text(
        json.dumps({"name": "Frozen", "bindings": {"FIST": {"key": "a", "mode": "tap"}}})
    )
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    resolved = config_mod._resolve_root()
    monkeypatch.setattr(config_mod, "ROOT", resolved)
    assert config_mod.ROOT == bundle
    assert Settings.load().stable_frames == 4
    assert list_profiles() == ["frozen_test"]
    assert Profile.load(resolve_profile_path("frozen_test")).name == "Frozen"


def test_settings_save_roundtrip_and_validation(tmp_path):
    target = tmp_path / "nested" / "default.json"
    s = Settings(camera_index=1, stable_frames=5, mirror=False)
    saved = s.save(target)
    assert saved == target
    loaded = Settings.load(target)
    assert loaded == s

    bad = Settings(detection_confidence=2.0)
    with pytest.raises(ConfigError):
        bad.save(target)


def test_profile_save_roundtrip_and_validation(tmp_path):
    target = tmp_path / "custom.json"
    p = Profile("Custom", {"PEACE": Binding("space", "tap")}, "desc")
    p.save(target)
    reloaded = Profile.load(target)
    assert reloaded == p

    bad = Profile("Bad", {"PEACE": Binding("bogus_key", "tap")})
    with pytest.raises(ConfigError):
        bad.save(target)


def test_two_hand_profile_schema_and_lookup(tmp_path):
    from gesturedrive.gestures import HandRole

    single = Profile.load(resolve_profile_path("hill_climb_racing"))
    assert single.is_two_hand is False
    assert single.bindings["OPEN_PALM"].hand is None

    two_hand = Profile.load(resolve_profile_path("racing_two_hand"))
    assert two_hand.is_two_hand is True
    assert two_hand.get_binding("OPEN_PALM", HandRole.LEFT).key == "right"
    assert two_hand.get_binding("OPEN_PALM", HandRole.RIGHT).key == "space"
    assert two_hand.get_binding("FIST", HandRole.LEFT).key == "left"
    assert two_hand.get_binding("FIST", HandRole.RIGHT) is None

    # Save & reload preserves multi-hand bindings
    saved_path = tmp_path / "two_hand_copy.json"
    two_hand.save(saved_path)
    reloaded = Profile.load(saved_path)
    assert reloaded.get_binding("OPEN_PALM", HandRole.RIGHT).key == "space"


def test_profile_rejects_invalid_hand_value(tmp_path):
    f = tmp_path / "bad_hand.json"
    f.write_text(
        json.dumps({"name": "x", "bindings": {"FIST": {"key": "a", "hand": "middle"}}})
    )
    with pytest.raises(ConfigError, match="Invalid hand"):
        Profile.load(f)
