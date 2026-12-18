"""End-to-end two-hand pipeline and single-hand regression tests."""
from __future__ import annotations

import threading

import numpy as np

from gesturedrive import app
from gesturedrive.config import Profile, Settings, resolve_profile_path
from tests.conftest import FakeBackend


class _SeqCamera:
    def __init__(self, frame_count: int, stop_event: threading.Event) -> None:
        self.opened = True
        self.alive = True
        self._remaining = frame_count
        self._stop_event = stop_event

    def start(self):
        return self

    def read(self, timeout: float = 1.0):
        if self._remaining <= 0:
            self._stop_event.set()
            return None
        self._remaining -= 1
        return np.zeros((64, 64, 3), dtype=np.uint8)

    def stop(self) -> None:
        pass


class _TwoHandDetector:
    def __init__(self, frame_hands: list[list[tuple[str, list[int]]]]) -> None:
        self._frame_hands = list(frame_hands)
        self.max_hands_requested: int | None = None

    def findHands(self, frame, draw: bool = True, flipType: bool = True):
        if not self._frame_hands:
            return [], frame
        entries = self._frame_hands.pop(0)
        hands = [{"type": side, "fingers": fingers} for side, fingers in entries]
        return hands, frame

    def fingersUp(self, hand):
        return list(hand["fingers"])


def test_two_hand_pipeline_selective_release_and_pause(monkeypatch) -> None:
    profile = Profile.load(resolve_profile_path("racing_two_hand"))
    settings = Settings(stable_frames=2, no_hand_release_frames=2, show_preview=False)
    stop_event = threading.Event()
    pause_event = threading.Event()
    backend = FakeBackend()

    # Frames 1-2: Left=OPEN_PALM (hold 'right'), Right=THUMBS_UP (tap 'esc')
    # Frames 3-4: Left leaves frame, Right=OPEN_PALM (tap 'space') -> only 'right' released
    # Frame 5: Left=FIST (hold 'left') -> wait 2 frames
    frame_seq = [
        [("Left", [1, 1, 1, 1, 1]), ("Right", [1, 0, 0, 0, 0])],
        [("Left", [1, 1, 1, 1, 1]), ("Right", [1, 0, 0, 0, 0])],
        [("Right", [1, 1, 1, 1, 1])],
        [("Right", [1, 1, 1, 1, 1])],
        [("Left", [0, 0, 0, 0, 0])],
        [("Left", [0, 0, 0, 0, 0])],
    ]
    detector = _TwoHandDetector(frame_seq)
    statuses: list[dict] = []

    def det_factory(maxHands, detectionCon):
        detector.max_hands_requested = maxHands
        return detector

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        pause_event=pause_event,
        on_status=statuses.append,
        camera_factory=lambda idx, w, h: _SeqCamera(len(frame_seq), stop_event),
        detector_factory=det_factory,
    )
    assert rc == 0
    assert detector.max_hands_requested == 2
    assert ("down", "right") in backend.events
    assert ("down", "esc") in backend.events
    assert ("up", "right") in backend.events
    assert ("down", "space") in backend.events
    # Held 'left' from final frames must be released by finally block
    assert backend.events[-1] == ("up", "left")
    assert any("L:OPEN_PALM" in s["gesture"] for s in statuses)


def test_single_hand_profiles_regression_keep_max_hands_1(monkeypatch) -> None:
    profile = Profile.load(resolve_profile_path("hill_climb_racing"))
    settings = Settings(stable_frames=1, no_hand_release_frames=1, max_hands=1, show_preview=False)
    stop_event = threading.Event()
    backend = FakeBackend()
    frame_seq = [[("Right", [1, 1, 1, 1, 1])], [("Right", [0, 0, 0, 0, 0])]]
    detector = _TwoHandDetector(frame_seq)

    def det_factory(maxHands, detectionCon):
        detector.max_hands_requested = maxHands
        return detector

    monkeypatch.setattr(app.cv2, "destroyAllWindows", lambda: None)
    rc = app.run_session(
        settings,
        profile,
        backend,
        stop_event=stop_event,
        camera_factory=lambda idx, w, h: _SeqCamera(len(frame_seq), stop_event),
        detector_factory=det_factory,
    )
    assert rc == 0
    assert detector.max_hands_requested == 1
    assert backend.events == [("down", "right"), ("up", "right"), ("down", "left"), ("up", "left")]
