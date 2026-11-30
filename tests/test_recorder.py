"""Headless unit tests for gesturedrive.recorder and custom gesture integration."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import gesturedrive.config as config_mod
import gesturedrive.gui as gui_mod
import gesturedrive.recorder as rec_mod
from gesturedrive.config import ConfigError, Profile
from gesturedrive.recorder import (
    CustomGestureMatcher,
    CustomGestureTemplate,
    GestureRecorder,
    dtw_distance,
    list_custom_gestures,
    normalize_landmarks,
    resample_sequence,
    validate_gesture_name,
)
from tests.test_calibration import _make_hand_landmarks
from tests.test_gui import _FakeCTkModule, _FakeCTkRoot


def test_recorder_module_has_no_opencv_import() -> None:
    assert "cv2" not in rec_mod.__dict__
    assert "cv2" not in Path(rec_mod.__file__).read_text(encoding="utf-8")


def test_validate_gesture_name_sanitization() -> None:
    assert validate_gesture_name(" wave_left ") == "wave_left"
    for bad in ("../evil", "has space", "", "OPEN_PALM", "none", "a" * 33):
        with pytest.raises(ConfigError):
            validate_gesture_name(bad)


def test_normalize_landmarks_invariance_and_guards() -> None:
    base = normalize_landmarks(_make_hand_landmarks(spread=0.8))
    shifted = normalize_landmarks(
        _make_hand_landmarks(spread=0.8, offset=(120.0, 240.0), scale=3.0)
    )
    assert base.shape == (21, 3)
    assert np.allclose(base, shifted, atol=1e-6)

    with pytest.raises(ValueError, match="21 landmarks"):
        normalize_landmarks([(0.0, 0.0)] * 4)
    with pytest.raises(ValueError, match="palm scale is zero"):
        normalize_landmarks([(5.0, 5.0, 0.0)] * 21)


def test_resample_sequence_shapes() -> None:
    frame = normalize_landmarks(_make_hand_landmarks(spread=0.5))
    repeated = resample_sequence([frame], target_frames=10)
    assert repeated.shape == (10, 21, 3)

    seq = [normalize_landmarks(_make_hand_landmarks(spread=0.2 + 0.1 * i)) for i in range(6)]
    up = resample_sequence(seq, target_frames=30)
    assert up.shape == (30, 21, 3)
    with pytest.raises(ValueError):
        resample_sequence([], target_frames=5)


def test_gesture_recorder_and_template_crud(tmp_path: Path) -> None:
    rec = GestureRecorder()
    rec.start("salute", kind="static")
    assert rec.add_frame([(0.0, 0.0)] * 2) is False
    assert rec.add_frame(_make_hand_landmarks(spread=1.0)) is True
    assert rec.state == "complete"
    tpl = rec.finalize()

    saved = tpl.save(tmp_path)
    assert saved.exists()
    assert list_custom_gestures(tmp_path) == ["salute"]
    loaded = CustomGestureTemplate.load(saved)
    assert loaded.name == "salute"
    assert loaded.kind == "static"
    assert CustomGestureTemplate.delete("salute", tmp_path) is True
    assert CustomGestureTemplate.delete("salute", tmp_path) is False


def test_dtw_distance_and_matcher_accuracy(tmp_path: Path) -> None:
    # Record a dynamic waving sequence (spread oscillates 0.2 -> 1.0)
    rec = GestureRecorder()
    rec.start("wave", kind="dynamic", target_frames=15)
    for i in range(15):
        rec.add_frame(_make_hand_landmarks(spread=0.2 + 0.05 * i))
    wave_tpl = rec.finalize()
    wave_tpl.save(tmp_path)

    # Corrupt file ignored gracefully by from_directory
    (tmp_path / "broken.json").write_text("{bad json")
    matcher = CustomGestureMatcher.from_directory(tmp_path, threshold=0.35)
    assert matcher.has_templates is True

    seq_a = np.asarray(wave_tpl.sequence, dtype=float)
    assert dtw_distance(seq_a, seq_a) == pytest.approx(0.0, abs=1e-6)

    # Feed live frames matching the wave trajectory
    matched = None
    for i in range(15):
        matched, _dist = matcher.match(_make_hand_landmarks(spread=0.2 + 0.05 * i))
    assert matched == "wave"

    # Very far pose is rejected
    matcher.reset()
    for _ in range(6):
        name, dist = matcher.match(_make_hand_landmarks(spread=5.0))
    assert name is None
    assert dist > 0.35


def test_profile_accepts_saved_custom_gesture(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "config" / "custom_gestures").mkdir(parents=True)
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(rec_mod, "ROOT", tmp_path)

    rec = GestureRecorder()
    rec.start("snap", kind="static")
    rec.add_frame(_make_hand_landmarks(spread=0.6))
    rec.finalize().save()

    pfile = tmp_path / "custom_prof.json"
    pfile.write_text(json.dumps({"name": "Custom", "bindings": {"snap": {"key": "m", "mode": "tap"}}}))
    prof = Profile.load(pfile)
    assert prof.bindings["snap"].key == "m"


def test_gui_custom_gesture_record_test_and_delete(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "profiles").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "profiles" / "hill_climb_racing.json").write_text(
        json.dumps({"name": "HCR", "bindings": {"OPEN_PALM": {"key": "right", "mode": "hold"}}})
    )
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(rec_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    win = gui_mod.GestureDriveGUI(root=_FakeCTkRoot(), confirm_handler=lambda _t, _m: True)
    dialog = win.open_record_gesture_dialog()
    dialog._name_entry.insert(0, "flick")
    dialog._kind_seg.set("static")
    dialog._start()
    assert dialog._feed_frame(_make_hand_landmarks(spread=0.9)) is True
    dialog._save_and_close()

    assert "flick" in list_custom_gestures()
    matched, _ = win.test_custom_gesture_match("flick", _make_hand_landmarks(spread=0.9))
    assert matched == "flick"
    assert win.delete_custom_gesture("flick") is True
    assert list_custom_gestures() == []
