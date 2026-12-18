"""Headless unit and integration tests for gesturedrive.mouse."""
from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np
import pytest

import gesturedrive.mouse as mouse_mod
from gesturedrive import app
from gesturedrive.config import ConfigError, Profile, Settings, resolve_profile_path
from gesturedrive.mouse import (
    CursorMapper,
    DryRunMouseBackend,
    MouseController,
    PinchState,
    clamp_coords,
    normalized_pinch_ratios,
)
from tests.conftest import FakeBackend
from tests.test_calibration import _make_hand_landmarks


class _FakeMouseBackend:
    def __init__(self, size: tuple[int, int] = (1920, 1080)) -> None:
        self._size = size
        self.events: list[tuple] = []

    def screen_size(self) -> tuple[int, int]:
        return self._size

    def move_to(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))

    def click(self) -> None:
        self.events.append(("click",))

    def right_click(self) -> None:
        self.events.append(("right_click",))

    def mouse_down(self) -> None:
        self.events.append(("down",))

    def mouse_up(self) -> None:
        self.events.append(("up",))

    def scroll(self, amount: int) -> None:
        self.events.append(("scroll", amount))


def _landmarks_with_pinch(
    index_tip: tuple[float, float],
    thumb_tip: tuple[float, float],
    middle_tip: tuple[float, float],
) -> list[tuple[float, float, float]]:
    pts = _make_hand_landmarks(spread=1.0)
    # Palm scale: 0=(0,0) -> 9=(0,-100) => 100.0 px
    pts[4] = (thumb_tip[0], thumb_tip[1], 0.0)
    pts[8] = (index_tip[0], index_tip[1], 0.0)
    pts[12] = (middle_tip[0], middle_tip[1], 0.0)
    return pts


def test_mouse_module_has_no_opencv_import() -> None:
    assert "cv2" not in mouse_mod.__dict__
    assert "cv2" not in Path(mouse_mod.__file__).read_text(encoding="utf-8")


def test_clamp_coords_and_dry_run_backend(caplog) -> None:
    assert clamp_coords(-50, 9999, 1920, 1080) == (0, 1079)

    dry = DryRunMouseBackend(width=1000, height=500)
    assert dry.screen_size() == (1000, 500)
    with caplog.at_level(logging.INFO):
        dry.move_to(1200, -10)
        dry.click()
        dry.right_click()
        dry.mouse_down()
        dry.mouse_up()
        dry.scroll(3)
    joined = "\n".join(rec.message for rec in caplog.records)
    assert "mouse move: (999, 0)" in joined
    assert "mouse click" in joined
    assert "mouse right_click" in joined
    assert "mouse down" in joined
    assert "mouse up" in joined
    assert "mouse scroll: 3" in joined


def test_cursor_mapper_active_box_ema_dead_zone_and_reset() -> None:
    with pytest.raises(ValueError):
        CursorMapper((1920, 1080), smoothing=0.0)
    with pytest.raises(ValueError):
        CursorMapper((1920, 1080), sensitivity=0.0)
    with pytest.raises(ValueError):
        CursorMapper((1920, 1080), frame_padding=0.5)

    mapper = CursorMapper((1000, 1000), smoothing=0.5, sensitivity=1.0, frame_padding=0.1, dead_zone_px=5.0)
    assert mapper.map_point(100, 100, 0, 480) is None

    # Center maps cleanly to center on first sample
    assert mapper.map_point(320, 240, 640, 480) == (500, 500)
    # Tiny 1px camera jitter stays inside dead zone
    assert mapper.map_point(321, 240, 640, 480) is None
    # Large jump smoothed via alpha=0.5 toward right edge (999)
    moved = mapper.map_point(640, 240, 640, 480)
    assert moved is not None
    assert 700 <= moved[0] <= 800
    mapper.reset()
    assert mapper.map_point(640, 240, 640, 480) == (999, 500)


def test_normalized_pinch_ratios_guards() -> None:
    assert normalized_pinch_ratios([(0.0, 0.0)] * 4) is None
    assert normalized_pinch_ratios([(0.0, 0.0, 0.0)] * 21) is None


def test_pinch_click_drag_right_click_and_release_all() -> None:
    t = [0.0]
    backend = _FakeMouseBackend((1000, 1000))
    ctrl = MouseController(
        backend,
        smoothing=1.0,
        sensitivity=1.0,
        frame_padding=0.0,
        dead_zone_px=0.0,
        pinch_threshold=0.25,
        drag_threshold_ms=300,
        pinch_stable_frames=2,
        right_click_cooldown_ms=400,
        clock=lambda: t[0],
    )
    frame_sz = (640, 480)

    # Quick pinch (2 frames pinched -> released at t=0.1 < 0.3s) => left click
    pinch_lm = _landmarks_with_pinch((320, 240), (325, 240), (400, 120))
    open_lm = _landmarks_with_pinch((320, 240), (220, 200), (400, 120))
    ctrl.update(pinch_lm, frame_sz)
    assert ctrl.update(pinch_lm, frame_sz) == PinchState.PINCH_PENDING.value
    t[0] = 0.1
    assert ctrl.update(open_lm, frame_sz) == PinchState.IDLE.value
    assert ("click",) in backend.events

    # Sustained pinch past 300ms => drag start, then release fingers => mouse_up + IDLE
    backend.events.clear()
    ctrl.update(pinch_lm, frame_sz)
    ctrl.update(pinch_lm, frame_sz)
    t[0] = 0.5
    assert ctrl.update(pinch_lm, frame_sz) == PinchState.DRAGGING.value
    assert ("down",) in backend.events
    assert ctrl.update(open_lm, frame_sz) == PinchState.IDLE.value
    assert ("up",) in backend.events

    # Sustained pinch past 300ms => drag start, then hand lost => release_all emits mouse_up
    backend.events.clear()
    ctrl.update(pinch_lm, frame_sz)
    ctrl.update(pinch_lm, frame_sz)
    t[0] = 1.0
    assert ctrl.update(pinch_lm, frame_sz) == PinchState.DRAGGING.value
    assert ("down",) in backend.events
    ctrl.update(None, frame_sz)
    assert backend.events[-1] == ("up",)
    assert ctrl.pinch_state == PinchState.IDLE

    # Thumb-to-middle pinch => right click with cooldown
    backend.events.clear()
    mid_pinch_lm = _landmarks_with_pinch((320, 240), (400, 120), (405, 122))
    ctrl.update(mid_pinch_lm, frame_sz)
    ctrl.update(mid_pinch_lm, frame_sz)
    assert backend.events.count(("right_click",)) == 1
    t[0] = 0.6  # inside 400ms cooldown
    ctrl.update(mid_pinch_lm, frame_sz)
    ctrl.update(mid_pinch_lm, frame_sz)
    assert backend.events.count(("right_click",)) == 1


def test_mouse_profile_and_app_session_integration(monkeypatch) -> None:
    profile = Profile.load(resolve_profile_path("mouse_control"))
    assert profile.mode == "mouse"

    stop_event = threading.Event()
    mouse_backend = _FakeMouseBackend((1000, 1000))
    pinch_lm = _landmarks_with_pinch((320, 240), (325, 240), (400, 120))
    open_lm = _landmarks_with_pinch((480, 240), (220, 200), (400, 120))

    class _MockCam:
        def __init__(self, idx, w, h) -> None:
            self.opened = True
            self.alive = True
            self._n = 4

        def start(self):
            return self

        def read(self, timeout=1.0):
            if self._n <= 0:
                stop_event.set()
                return None
            self._n -= 1
            return np.zeros((480, 640, 3), dtype=np.uint8)

        def stop(self) -> None:
            pass

    lms = [open_lm, pinch_lm, pinch_lm, open_lm]

    class _MockDet:
        def __init__(self, **kw) -> None:
            pass

        def findHands(self, frame, draw=True, flipType=True):
            lm = lms.pop(0) if lms else open_lm
            return [{"lmList": lm}], frame

        def fingersUp(self, hand):
            return [0, 1, 0, 0, 0]

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        Settings(show_preview=False),
        profile,
        FakeBackend(),
        stop_event=stop_event,
        mouse_backend=mouse_backend,
        camera_factory=_MockCam,
        detector_factory=_MockDet,
    )
    assert rc == 0
    assert any(ev[0] == "move" for ev in mouse_backend.events)
    assert ("click",) in mouse_backend.events


def test_profile_rejects_invalid_mode(tmp_path: Path) -> None:
    p = tmp_path / "bad_mode.json"
    p.write_text('{"name": "Bad", "mode": "joystick", "bindings": {}}')
    with pytest.raises(ConfigError, match="Invalid profile mode"):
        Profile.load(p)


def test_pyautogui_mouse_backend_mocked(monkeypatch) -> None:
    import sys
    import types

    calls: list[tuple] = []
    fake_pg = types.ModuleType("pyautogui")
    fake_pg.PAUSE = 0.1
    fake_pg.FAILSAFE = True
    fake_pg.size = lambda: (1280, 720)
    fake_pg.moveTo = lambda x, y: calls.append(("move", x, y))
    fake_pg.click = lambda: calls.append(("click",))
    fake_pg.rightClick = lambda: calls.append(("right_click",))
    fake_pg.mouseDown = lambda: calls.append(("down",))
    fake_pg.mouseUp = lambda: calls.append(("up",))
    fake_pg.scroll = lambda amt: calls.append(("scroll", amt))
    monkeypatch.setitem(sys.modules, "pyautogui", fake_pg)

    backend = mouse_mod.PyAutoGUIMouseBackend()
    assert fake_pg.PAUSE == 0
    assert fake_pg.FAILSAFE is False
    assert backend.screen_size() == (1280, 720)
    backend.move_to(2000, -10)
    backend.click()
    backend.right_click()
    backend.mouse_down()
    backend.mouse_down()  # idempotent when already down
    backend.mouse_up()
    backend.mouse_up()  # idempotent when already up
    backend.scroll(-4)

    assert calls == [
        ("move", 1279, 0),
        ("click",),
        ("right_click",),
        ("down",),
        ("up",),
        ("scroll", -4),
    ]


def test_mouse_mode_pause_releases_drag_and_dry_run_logs(monkeypatch, caplog) -> None:
    profile = Profile.load(resolve_profile_path("mouse_control"))
    stop_event = threading.Event()
    pause_event = threading.Event()
    mouse_backend = _FakeMouseBackend((1000, 1000))
    pinch_lm = _landmarks_with_pinch((320, 240), (325, 240), (400, 120))
    statuses: list[dict] = []
    frame_count = [0]

    class _MockCam:
        def __init__(self, idx, w, h) -> None:
            self.opened = True
            self.alive = True

        def start(self):
            return self

        def read(self, timeout=1.0):
            frame_count[0] += 1
            if frame_count[0] == 4:
                pause_event.set()
            elif frame_count[0] >= 6:
                stop_event.set()
                return None
            return np.zeros((480, 640, 3), dtype=np.uint8)

        def stop(self) -> None:
            pass

    class _MockDet:
        def __init__(self, **kw) -> None:
            pass

        def findHands(self, frame, draw=True, flipType=True):
            return [{"lmList": pinch_lm}], frame

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    # Trigger drag immediately by setting drag_threshold_ms=0
    settings = Settings(show_preview=False, drag_threshold_ms=0)
    rc = app.run_session(
        settings,
        profile,
        FakeBackend(),
        stop_event=stop_event,
        pause_event=pause_event,
        on_status=statuses.append,
        mouse_backend=mouse_backend,
        camera_factory=_MockCam,
        detector_factory=_MockDet,
    )
    assert rc == 0
    assert ("down",) in mouse_backend.events
    assert ("up",) in mouse_backend.events
    assert any(s["paused"] for s in statuses)

    # Also verify dry_run=True instantiates DryRunMouseBackend automatically
    stop_dry = threading.Event()
    dry_frames = [0]

    class _DryCam(_MockCam):
        def read(self, timeout=1.0):
            dry_frames[0] += 1
            if dry_frames[0] > 2:
                stop_dry.set()
                return None
            return np.zeros((480, 640, 3), dtype=np.uint8)

    with caplog.at_level(logging.INFO):
        rc2 = app.run_session(
            Settings(show_preview=False),
            profile,
            FakeBackend(),
            stop_event=stop_dry,
            dry_run=True,
            camera_factory=_DryCam,
            detector_factory=_MockDet,
        )
    assert rc2 == 0
    assert any("[dry-run] mouse move" in r.message for r in caplog.records)
