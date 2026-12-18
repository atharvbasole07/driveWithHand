"""Hardware-free unit tests for gesturedrive.app CLI, HUD, and loop."""
from __future__ import annotations

import threading

import numpy as np
import pytest

from gesturedrive import __version__, app
from gesturedrive.config import Binding, Profile, Settings
from gesturedrive.gestures import Gesture
from tests.conftest import FakeBackend, FakeHandDetector


def test_parse_args_defaults() -> None:
    args = app.parse_args([])
    assert args.profile == "hill_climb_racing"
    assert args.config is None
    assert args.camera is None
    assert args.dry_run is False
    assert args.no_preview is False
    assert args.list_profiles is False
    assert args.gui is False
    assert args.tray is False
    assert args.verbose is False


def test_parse_args_overrides() -> None:
    args = app.parse_args(
        ["-p", "slideshow", "--camera", "2", "--dry-run", "--no-preview", "-v"]
    )
    assert args.profile == "slideshow"
    assert args.camera == 2
    assert args.dry_run is True
    assert args.no_preview is True
    assert args.verbose is True


def test_parse_args_version(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        app.parse_args(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_main_list_profiles(capsys) -> None:
    rc = app.main(["--list-profiles"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "hill_climb_racing" in out
    assert "slideshow" in out


def test_main_invalid_profile_returns_exit_code_2() -> None:
    rc = app.main(["-p", "nonexistent_profile_xyz"])
    assert rc == 2


def test_main_camera_not_opened_returns_1(monkeypatch) -> None:
    class UnopenedCamera:
        def __init__(self, index: int, width: int, height: int) -> None:
            self.opened = False

    monkeypatch.setattr(app, "ThreadedCamera", UnopenedCamera)
    monkeypatch.setattr(app, "HandDetector", lambda **kwargs: FakeHandDetector())

    rc = app.main(["--dry-run", "--no-preview"])
    assert rc == 1


def test_draw_hud_renders_without_error() -> None:
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    profile = Profile("Test", {"OPEN_PALM": Binding("right", "hold")})

    app.draw_hud(frame, profile, Gesture.OPEN_PALM, fps=24.5, latency_ms=12.3, paused=False, dry_run=True)
    app.draw_hud(frame, profile, Gesture.NONE, fps=0.0, latency_ms=0.0, paused=True, dry_run=False)
    assert frame.sum() > 0


def test_run_loop_pause_and_quit_releases_held_keys(monkeypatch) -> None:
    blank = np.zeros((64, 64, 3), dtype=np.uint8)
    frames = [blank.copy() for _ in range(8)]

    class MockCamera:
        def __init__(self, index: int, width: int, height: int) -> None:
            self.opened = True
            self.alive = True
            self.stopped = False

        def start(self):
            return self

        def read(self, timeout: float = 1.0):
            return frames.pop(0) if frames else None

        def stop(self) -> None:
            self.stopped = True

    # 3 frames of OPEN_PALM (stable_frames=3 -> triggers down), then pause ('p'), then quit ('q').
    detector = FakeHandDetector(
        responses=[
            ([{"id": 0}], [1, 1, 1, 1, 1]),
            ([{"id": 0}], [1, 1, 1, 1, 1]),
            ([{"id": 0}], [1, 1, 1, 1, 1]),
            ([{"id": 0}], [1, 1, 1, 1, 1]),
            ([{"id": 0}], [1, 1, 1, 1, 1]),
        ]
    )

    events: list[tuple[str, str]] = []

    class RecordingDryBackend:
        def key_down(self, key: str) -> None:
            events.append(("down", key))

        def key_up(self, key: str) -> None:
            events.append(("up", key))

    keys = [0, 0, 0, ord("p"), ord("q")]
    monkeypatch.setattr(app, "ThreadedCamera", MockCamera)
    monkeypatch.setattr(app, "HandDetector", lambda **kwargs: detector)
    monkeypatch.setattr(app, "DryRunBackend", RecordingDryBackend)
    monkeypatch.setattr(app.cv2, "imshow", lambda title, img: None)
    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    monkeypatch.setattr(app.cv2, "waitKey", lambda ms: keys.pop(0) if keys else ord("q"))

    rc = app.main(["-p", "hill_climb_racing", "--dry-run"])
    assert rc == 0
    assert events == [("down", "right"), ("up", "right")]


def test_run_session_stop_pause_and_status_callback(monkeypatch) -> None:
    blank = np.zeros((64, 64, 3), dtype=np.uint8)
    stop_event = threading.Event()
    pause_event = threading.Event()
    statuses: list[dict] = []

    class MockCamera:
        def __init__(self, index: int, width: int, height: int) -> None:
            self.opened = True
            self.alive = True
            self.stopped = False
            self.calls = 0

        def start(self):
            return self

        def read(self, timeout: float = 1.0):
            self.calls += 1
            if self.calls == 3:
                # Next iteration pauses and triggers callback error resilience check
                pause_event.set()
            if self.calls >= 4:
                stop_event.set()
            return blank.copy()

        def stop(self) -> None:
            self.stopped = True

    detector = FakeHandDetector(
        responses=[
            ([{"id": 0}], [1, 1, 1, 1, 1]),
            ([{"id": 0}], [1, 1, 1, 1, 1]),
            ([{"id": 0}], [1, 1, 1, 1, 1]),
        ]
    )
    backend = FakeBackend()
    settings = Settings(stable_frames=2, show_preview=False, process_every=1)
    profile = Profile("t", {"OPEN_PALM": Binding("right", "hold")})

    def on_status(payload: dict) -> None:
        statuses.append(payload)
        if len(statuses) == 1:
            raise RuntimeError("boom in callback")

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        pause_event=pause_event,
        on_status=on_status,
        camera_factory=MockCamera,
        detector_factory=lambda **kw: detector,
    )
    assert rc == 0
    assert backend.events == [("down", "right"), ("up", "right")]
    assert len(statuses) >= 3
    assert statuses[-1]["paused"] is True


def test_run_session_process_every_advances_stabilizer_only_on_processed_frames(monkeypatch) -> None:
    blank = np.zeros((64, 64, 3), dtype=np.uint8)
    stop_event = threading.Event()

    class MockCamera:
        def __init__(self, index: int, width: int, height: int) -> None:
            self.opened = True
            self.alive = True
            self.calls = 0

        def start(self):
            return self

        def read(self, timeout: float = 1.0):
            self.calls += 1
            if self.calls >= 3:
                stop_event.set()
            return blank.copy()

        def stop(self) -> None:
            pass

    # Only frame 2 is processed when process_every=2 (frames 1 and 3 skipped),
    # so stable_frames=2 must NOT fire after just 3 camera frames.
    detector = FakeHandDetector(responses=[([{"id": 0}], [1, 1, 1, 1, 1])])
    backend = FakeBackend()
    settings = Settings(stable_frames=2, process_every=2, show_preview=False)
    profile = Profile("t", {"OPEN_PALM": Binding("right", "hold")})

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        camera_factory=MockCamera,
        detector_factory=lambda **kw: detector,
    )
    assert rc == 0
    assert backend.events == []


def test_parse_args_and_main_gui_dispatch(monkeypatch) -> None:
    import gesturedrive.gui as gui_mod

    args = app.parse_args(["--gui"])
    assert args.gui is True

    called = {"count": 0}

    def fake_launch() -> int:
        called["count"] += 1
        return 0

    monkeypatch.setattr(gui_mod, "launch_gui", fake_launch)
    assert app.main(["--gui"]) == 0
    assert called["count"] == 1


def test_launch_gui_missing_customtkinter_returns_1(monkeypatch) -> None:
    import gesturedrive.gui as gui_mod

    monkeypatch.setattr(gui_mod, "ctk", None)
    assert gui_mod.launch_gui() == 1


def test_parse_args_and_main_tray_dispatch(monkeypatch) -> None:
    import gesturedrive.tray as tray_mod

    args = app.parse_args(["--tray", "-p", "slideshow", "--dry-run"])
    assert args.tray is True

    captured: dict = {}

    def fake_launch_tray(*, settings, profile_name: str, dry_run: bool) -> int:
        captured["profile_name"] = profile_name
        captured["dry_run"] = dry_run
        return 0

    monkeypatch.setattr(tray_mod, "launch_tray", fake_launch_tray)
    assert app.main(["--tray", "-p", "slideshow", "--dry-run"]) == 0
    assert captured == {"profile_name": "slideshow", "dry_run": True}


def test_draw_hud_two_hand_status_text() -> None:
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    profile = Profile("Two", {"OPEN_PALM": Binding("right", "hold", "left")})
    app.draw_hud(frame, profile, Gesture.NONE, 22.0, 10.0, False, False, status_text="L:OPEN_PALM R:FIST")
    assert frame.sum() > 0


def test_parse_args_and_invalid_calibration_returns_2(tmp_path) -> None:
    missing = tmp_path / "missing_cal.json"
    args = app.parse_args(["--calibration", str(missing)])
    assert args.calibration == missing
    assert app.main(["--calibration", str(missing)]) == 2
