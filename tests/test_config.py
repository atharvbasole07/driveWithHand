import json

import pytest

from gesturedrive.config import ConfigError, Profile, Settings, list_profiles, resolve_profile_path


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
    assert Profile.load(resolve_profile_path(name)).bindings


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
