"""End-to-end cross-module integration tests and architecture boundary checks (INT-001)."""
from __future__ import annotations

import ast
import importlib
import json
import threading
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import gesturedrive.config as config_mod
import gesturedrive.gui as gui_mod
import gesturedrive.recorder as rec_mod
import gesturedrive.tray as tray_mod
from gesturedrive import app
from gesturedrive.calibration import CALIBRATION_GESTURES, CalibrationSession
from gesturedrive.config import Profile, Settings, resolve_profile_path
from gesturedrive.recorder import CustomGestureMatcher, GestureRecorder
from tests.conftest import FakeBackend, FakeHandDetector
from tests.test_calibration import _make_hand_landmarks
from tests.test_gui import _FakeCTkModule, _FakeCTkRoot
from tests.test_mouse import _FakeMouseBackend, _landmarks_with_pinch
from tests.test_tray import _fake_tray_module, _FakeIcon

PURE_AND_UI_MODULES = (
    "gesturedrive.gestures",
    "gesturedrive.config",
    "gesturedrive.controller",
    "gesturedrive.calibration",
    "gesturedrive.recorder",
    "gesturedrive.mouse",
    "gesturedrive.gui",
    "gesturedrive.tray",
)


@pytest.mark.parametrize("mod_name", PURE_AND_UI_MODULES)
def test_no_opencv_or_mediapipe_imports_outside_camera_and_app(mod_name: str) -> None:
    mod = importlib.import_module(mod_name)
    assert "cv2" not in mod.__dict__
    assert "mediapipe" not in mod.__dict__

    tree = ast.parse(Path(mod.__file__).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "cv2" not in imported
    assert "mediapipe" not in imported


class _ScriptedCamera:
    """Mock camera supporting timeout frames (None while alive), disconnect, and KeyboardInterrupt."""

    def __init__(self, script: list[object], stop_event: threading.Event) -> None:
        self.opened = True
        self.alive = True
        self._script = list(script)
        self._stop_event = stop_event
        self.stopped = False

    def start(self):
        return self

    def read(self, timeout: float = 1.0):
        if not self._script:
            self._stop_event.set()
            return None
        item = self._script.pop(0)
        if isinstance(item, str):
            if item == "DISCONNECT":
                self.alive = False
                return None
            if item == "TIMEOUT":
                return None
            if item == "INTERRUPT":
                raise KeyboardInterrupt
        return item

    def stop(self) -> None:
        self.stopped = True


@pytest.mark.parametrize(
    ("profile_name", "frames_data", "expected_events"),
    [
        (
            "hill_climb_racing",
            [([{"id": 0}], [1, 1, 1, 1, 1]), ([0], [0, 0, 0, 0, 0])],
            [("down", "right"), ("up", "right"), ("down", "left"), ("up", "left")],
        ),
        (
            "slideshow",
            [([{"id": 0}], [0, 1, 0, 0, 0]), ([0], [0, 1, 1, 0, 0])],
            [("down", "left"), ("up", "left"), ("down", "right"), ("up", "right")],
        ),
    ],
)
def test_single_hand_profiles_end_to_end(
    monkeypatch, profile_name: str, frames_data: list[tuple[list[dict], list[int]]], expected_events
) -> None:
    profile = Profile.load(resolve_profile_path(profile_name))
    settings = Settings(stable_frames=1, no_hand_release_frames=1, tap_cooldown_ms=0, show_preview=False)
    stop_event = threading.Event()
    backend = FakeBackend()

    fixed_frames = [([{"id": idx}], fingers) for idx, (_h, fingers) in enumerate(frames_data)]
    detector = FakeHandDetector(responses=fixed_frames)
    cam_frames = [np.zeros((64, 64, 3), dtype=np.uint8) for _ in fixed_frames]

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        camera_factory=lambda _i, _w, _h: _ScriptedCamera(cam_frames, stop_event),
        detector_factory=lambda **_kw: detector,
    )
    assert rc == 0
    assert backend.events == expected_events


def test_calibrated_classifier_active_in_run_session(monkeypatch) -> None:
    session = CalibrationSession(samples_per_gesture=2)
    for idx, _g in enumerate(CALIBRATION_GESTURES):
        lm = _make_hand_landmarks(spread=0.2 * (idx + 1))
        session.add_sample(lm)
        session.add_sample(lm)
    cal_profile = session.build_profile()

    # THUMBS_UP is index 4 => spread=1.0; noisy binary fingers [0,0,0,0,0] would normally classify as FIST.
    thumbs_lm = _make_hand_landmarks(spread=1.0)
    profile = Profile.load(resolve_profile_path("hill_climb_racing"))
    settings = Settings(stable_frames=1, tap_cooldown_ms=0, show_preview=False)
    stop_event = threading.Event()
    backend = FakeBackend()

    class _Det:
        def findHands(self, frame, draw=True, flipType=True):
            return [{"lmList": thumbs_lm}], frame

        def fingersUp(self, hand):
            return [0, 0, 0, 0, 0]

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        calibration_profile=cal_profile,
        camera_factory=lambda _i, _w, _h: _ScriptedCamera(
            [np.zeros((64, 64, 3), dtype=np.uint8)], stop_event
        ),
        detector_factory=lambda **_kw: _Det(),
    )
    assert rc == 0
    # THUMBS_UP in hill_climb_racing maps to tap 'esc' -> down/up 'esc'
    assert backend.events == [("down", "esc"), ("up", "esc")]


def test_custom_gesture_matched_and_dispatched_in_run_session(monkeypatch, tmp_path: Path) -> None:
    custom_dir = tmp_path / "config" / "custom_gestures"
    custom_dir.mkdir(parents=True)
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(rec_mod, "ROOT", tmp_path)

    rec = GestureRecorder()
    rec.start("salute_go", kind="static")
    salute_lm = _make_hand_landmarks(spread=0.75)
    rec.add_frame(salute_lm)
    rec.finalize().save(custom_dir)

    prof_path = tmp_path / "custom.json"
    prof_path.write_text(
        json.dumps({"name": "Custom", "bindings": {"salute_go": {"key": "m", "mode": "tap"}}}),
        encoding="utf-8",
    )
    profile = Profile.load(prof_path)
    matcher = CustomGestureMatcher.from_directory(custom_dir)
    stop_event = threading.Event()
    backend = FakeBackend()

    class _Det:
        def findHands(self, frame, draw=True, flipType=True):
            return [{"lmList": salute_lm}], frame

        def fingersUp(self, hand):
            # Ambiguous finger pattern -> Gesture.NONE so custom matcher runs
            return [1, 0, 1, 0, 1]

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        Settings(stable_frames=1, tap_cooldown_ms=0, show_preview=False),
        profile,
        backend,
        stop_event=stop_event,
        custom_matcher=matcher,
        camera_factory=lambda _i, _w, _h: _ScriptedCamera(
            [np.zeros((64, 64, 3), dtype=np.uint8)], stop_event
        ),
        detector_factory=lambda **_kw: _Det(),
    )
    assert rc == 0
    assert backend.events == [("down", "m"), ("up", "m")]


def test_mouse_mode_click_drag_and_interrupt_release(monkeypatch) -> None:
    profile = Profile.load(resolve_profile_path("mouse_control"))
    pinch_lm = _landmarks_with_pinch((320, 240), (325, 240), (400, 120))
    open_lm = _landmarks_with_pinch((480, 240), (220, 200), (400, 120))
    lm_seq = [open_lm, pinch_lm, pinch_lm, open_lm, pinch_lm, pinch_lm, pinch_lm]
    mouse_backend = _FakeMouseBackend((1000, 1000))
    stop_event = threading.Event()

    class _Det:
        def findHands(self, frame, draw=True, flipType=True):
            lm = lm_seq.pop(0) if lm_seq else pinch_lm
            return [{"lmList": lm}], frame

    # Last script item raises KeyboardInterrupt while dragging (drag_threshold_ms=0)
    script: list[object] = [np.zeros((480, 640, 3), dtype=np.uint8) for _ in range(7)] + ["INTERRUPT"]
    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        Settings(show_preview=False, drag_threshold_ms=0),
        profile,
        FakeBackend(),
        stop_event=stop_event,
        mouse_backend=mouse_backend,
        camera_factory=lambda _i, _w, _h: _ScriptedCamera(script, stop_event),
        detector_factory=lambda **_kw: _Det(),
    )
    assert rc == 0
    assert ("down",) in mouse_backend.events
    assert mouse_backend.events[-1] == ("up",)


def test_camera_timeout_recovery_and_permanent_disconnect_releases_keys(monkeypatch) -> None:
    profile = Profile.load(resolve_profile_path("hill_climb_racing"))
    settings = Settings(stable_frames=1, show_preview=False)
    stop_event = threading.Event()
    backend = FakeBackend()
    blank = np.zeros((64, 64, 3), dtype=np.uint8)
    # TIMEOUT recovers; next frame holds 'right'; DISCONNECT aborts with rc=1 and releases 'right'
    script: list[object] = ["TIMEOUT", blank, "DISCONNECT"]
    detector = FakeHandDetector(responses=[([{"id": 0}], [1, 1, 1, 1, 1])])

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        camera_factory=lambda _i, _w, _h: _ScriptedCamera(script, stop_event),
        detector_factory=lambda **_kw: detector,
    )
    assert rc == 1
    assert backend.events == [("down", "right"), ("up", "right")]


def test_profile_switching_across_keyboard_two_hand_and_mouse_in_tray_and_gui(monkeypatch) -> None:
    # Tray switching across all 3 profile modes
    started = threading.Event()
    modes_seen: list[str] = []

    def fake_runner(_settings, profile, _backend, *, stop_event, pause_event, dry_run):
        modes_seen.append(f"{profile.name}:{profile.mode}:{profile.is_two_hand}")
        started.set()
        stop_event.wait(timeout=2.0)
        return 0

    mgr = tray_mod.TrayManager(
        settings=Settings(),
        profile_name="hill_climb_racing",
        dry_run=True,
        session_runner=fake_runner,
        tray_module=_fake_tray_module(),
        hotkeys_factory=lambda _m: SimpleNamespace(start=lambda: None, stop=lambda: None),
    )
    mgr.icon = _FakeIcon("GestureDrive", None, "", mgr.build_menu())
    assert mgr.start_engine() is True
    assert started.wait(timeout=1.0)
    for target in ("racing_two_hand", "mouse_control", "hill_climb_racing"):
        started.clear()
        mgr.switch_profile(target)
        assert started.wait(timeout=1.0)
    mgr.exit_app()
    assert any(":mouse:False" in m for m in modes_seen)
    assert any(":keyboard:True" in m for m in modes_seen)

    # GUI profile switching across single-hand, two-hand, and mouse profiles
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())
    win = gui_mod.GestureDriveGUI(root=_FakeCTkRoot(), confirm_handler=lambda _t, _m: True)
    for pname, expected_mode in (
        ("hill_climb_racing", "keyboard"),
        ("racing_two_hand", "keyboard"),
        ("mouse_control", "mouse"),
    ):
        win.on_profile_selected(pname)
        assert win.selected_profile is not None
        assert win.selected_profile.mode == expected_mode
