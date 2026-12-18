"""Headless unit tests for gesturedrive.calibration and GUI calibration wizard."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import gesturedrive.calibration as cal_mod
import gesturedrive.config as config_mod
import gesturedrive.gui as gui_mod
from gesturedrive.calibration import (
    CALIBRATION_GESTURES,
    FEATURE_COUNT,
    CalibratedClassifier,
    CalibrationProfile,
    CalibrationSession,
    extract_hand_features,
)
from gesturedrive.config import ConfigError
from gesturedrive.gestures import Gesture
from tests.test_gui import _FakeCTkModule, _FakeCTkRoot


def _make_hand_landmarks(spread: float = 1.0, offset: tuple[float, float] = (0.0, 0.0), scale: float = 1.0):
    """Build synthetic 21-landmark hand coordinates with controllable finger spread."""
    ox, oy = offset
    pts = [(ox, oy, 0.0)] * 21
    # Wrist 0, middle MCP 9 -> palm scale = 100 * scale
    pts[0] = (ox, oy, 0.0)
    pts[9] = (ox, oy - 100.0 * scale, 0.0)
    # Bases/MCPs
    pts[2] = (ox - 30.0 * scale, oy - 40.0 * scale, 0.0)
    pts[5] = (ox - 20.0 * scale, oy - 95.0 * scale, 0.0)
    pts[13] = (ox + 20.0 * scale, oy - 95.0 * scale, 0.0)
    pts[17] = (ox + 40.0 * scale, oy - 85.0 * scale, 0.0)
    # Tips controlled by spread
    pts[4] = (ox - (35.0 + 40.0 * spread) * scale, oy - (50.0 + 30.0 * spread) * scale, 0.0)
    pts[8] = (ox - 20.0 * scale, oy - (100.0 + 90.0 * spread) * scale, 0.0)
    pts[12] = (ox, oy - (105.0 + 95.0 * spread) * scale, 0.0)
    pts[16] = (ox + 20.0 * scale, oy - (100.0 + 85.0 * spread) * scale, 0.0)
    pts[20] = (ox + 40.0 * scale, oy - (90.0 + 70.0 * spread) * scale, 0.0)
    return pts


def test_calibration_module_has_no_opencv_import() -> None:
    assert "cv2" not in cal_mod.__dict__
    assert "cv2" not in Path(cal_mod.__file__).read_text(encoding="utf-8")


def test_extract_hand_features_invariance_and_guards() -> None:
    base = extract_hand_features(_make_hand_landmarks(spread=1.0))
    shifted_scaled = extract_hand_features(
        _make_hand_landmarks(spread=1.0, offset=(250.0, 140.0), scale=2.5)
    )
    assert len(base) == FEATURE_COUNT
    assert base == pytest.approx(shifted_scaled, rel=1e-6)

    with pytest.raises(ValueError, match="21 landmarks"):
        extract_hand_features([(0.0, 0.0)] * 5)
    with pytest.raises(ValueError, match="at least 2"):
        extract_hand_features([(0.0,)] * 21)
    with pytest.raises(ValueError, match="palm scale is zero"):
        extract_hand_features([(10.0, 10.0, 0.0)] * 21)


def test_calibration_session_and_profile_roundtrip(tmp_path: Path) -> None:
    session = CalibrationSession(samples_per_gesture=2)
    assert session.current_gesture == Gesture.OPEN_PALM
    assert session.add_sample([(0.0, 0.0)] * 3) is False  # invalid skipped

    with pytest.raises(ValueError, match="not complete"):
        session.build_profile()

    for idx, _g in enumerate(CALIBRATION_GESTURES):
        lm = _make_hand_landmarks(spread=0.2 + 0.2 * idx)
        assert session.add_sample(lm) is True
        assert session.add_sample(lm) is True

    assert session.is_complete is True
    assert session.overall_progress == 1.0

    profile = session.build_profile()
    target = tmp_path / "calibration.json"
    profile.save(target)
    reloaded = CalibrationProfile.load(target)
    assert reloaded.stats.keys() == {g.name for g in CALIBRATION_GESTURES}


def test_calibration_profile_rejects_invalid_files(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{bad json")
    with pytest.raises(ConfigError):
        CalibrationProfile.load(bad)

    bad.write_text(json.dumps({"gestures": {"WAVE": {"mean": [0] * FEATURE_COUNT, "std": [0] * FEATURE_COUNT}}}))
    with pytest.raises(ConfigError, match="Unknown calibration gesture"):
        CalibrationProfile.load(bad)

    bad.write_text(json.dumps({"gestures": {"FIST": {"mean": [0.0], "std": [0.0]}}}))
    with pytest.raises(ConfigError, match="length"):
        CalibrationProfile.load(bad)


def test_calibrated_classifier_matching_and_fallback() -> None:
    # Without profile -> falls back to standard classify()
    no_cal = CalibratedClassifier(None)
    assert no_cal.classify_hand([0, 1, 1, 0, 0], _make_hand_landmarks()) == Gesture.PEACE

    session = CalibrationSession(samples_per_gesture=2)
    for idx, _g in enumerate(CALIBRATION_GESTURES):
        lm = _make_hand_landmarks(spread=0.1 * (idx + 1))
        session.add_sample(lm)
        session.add_sample(lm)
    cal = session.build_profile()

    clf = CalibratedClassifier(cal, z_threshold=2.0)
    # Exact match for THUMBS_UP (idx=4 -> spread=0.5) even if finger vector is noisy
    assert clf.classify_hand([0, 0, 0, 0, 0], _make_hand_landmarks(spread=0.5)) == Gesture.THUMBS_UP
    # Far outlier falls back to binary finger classify()
    assert clf.classify_hand([0, 1, 0, 0, 0], _make_hand_landmarks(spread=8.0)) == Gesture.POINT


def test_gui_calibration_wizard_and_reset(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "profiles").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "profiles" / "hill_climb_racing.json").write_text(
        json.dumps({"name": "HCR", "bindings": {"OPEN_PALM": {"key": "right", "mode": "hold"}}})
    )
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(cal_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    win = gui_mod.GestureDriveGUI(root=_FakeCTkRoot(), confirm_handler=lambda _t, _m: True)
    dialog = win.open_calibration_wizard(samples_per_gesture=1)
    lm = _make_hand_landmarks(spread=1.0)
    for _ in CALIBRATION_GESTURES:
        assert dialog._feed_sample(lm) is True
    assert dialog._session.is_complete is True
    dialog._save_and_close()
    assert (tmp_path / "config" / "calibration.json").exists()

    assert win.reset_calibration() is True
    assert not (tmp_path / "config" / "calibration.json").exists()
