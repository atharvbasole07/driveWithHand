"""Shared pytest fixtures for hardware-free GestureDrive unit tests."""
from __future__ import annotations

import numpy as np
import pytest

from gesturedrive.config import Binding, Profile


class FakeBackend:
    """In-memory KeyBackend recording all key_down / key_up events."""

    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def key_down(self, key: str) -> None:
        self.events.append(("down", key))

    def key_up(self, key: str) -> None:
        self.events.append(("up", key))


class FakeVideoCapture:
    """Controllable stand-in for cv2.VideoCapture."""

    def __init__(
        self,
        frames: list[np.ndarray] | None = None,
        opened: bool = True,
    ) -> None:
        self._frames = list(frames) if frames is not None else []
        self._opened = opened
        self.released = False
        self.props: dict[int, float] = {}

    def isOpened(self) -> bool:
        return self._opened

    def set(self, prop_id: int, value: float) -> bool:
        self.props[prop_id] = value
        return True

    def read(self) -> tuple[bool, np.ndarray | None]:
        if not self._frames:
            return False, None
        return True, self._frames.pop(0)

    def release(self) -> None:
        self.released = True


class FakeHandDetector:
    """Controllable stand-in for cvzone.HandTrackingModule.HandDetector."""

    def __init__(self, responses: list[tuple[list[dict], list[int]]] | None = None) -> None:
        self._responses = list(responses) if responses is not None else []
        self._current_fingers: list[int] = [0, 0, 0, 0, 0]

    def findHands(
        self, frame: np.ndarray, draw: bool = True, flipType: bool = True
    ) -> tuple[list[dict], np.ndarray]:
        if not self._responses:
            return [], frame
        hands, fingers = self._responses.pop(0)
        self._current_fingers = fingers
        return hands, frame

    def fingersUp(self, hand: dict) -> list[int]:
        return list(self._current_fingers)


@pytest.fixture
def fake_backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def sample_profile() -> Profile:
    return Profile(
        name="Test Profile",
        bindings={
            "OPEN_PALM": Binding("right", "hold"),
            "FIST": Binding("left", "hold"),
            "THUMBS_UP": Binding("esc", "tap"),
        },
        description="Test fixture profile",
    )
