"""Gesture vocabulary, classification and debouncing.

Pure logic, with no OpenCV or MediaPipe imports, so it is fast to unit test.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum


class Gesture(str, Enum):
    NONE = "NONE"
    OPEN_PALM = "OPEN_PALM"
    FIST = "FIST"
    POINT = "POINT"
    PEACE = "PEACE"
    THUMBS_UP = "THUMBS_UP"


class HandRole(str, Enum):
    LEFT = "left"
    RIGHT = "right"


@dataclass(frozen=True)
class HandState:
    role: HandRole
    gesture: Gesture
    fingers: tuple[int, ...]
    landmarks: tuple[tuple[float, ...], ...] = ()


# Finger order: (thumb, index, middle, ring, pinky). 1 = extended.
_EXACT = {
    (1, 0, 0, 0, 0): Gesture.THUMBS_UP,
    (0, 1, 0, 0, 0): Gesture.POINT,
    (0, 1, 1, 0, 0): Gesture.PEACE,
    (0, 0, 0, 0, 0): Gesture.FIST,
}


def classify(fingers: Sequence[int]) -> Gesture:
    """Map a 5-element finger-up list to a Gesture."""
    if len(fingers) != 5:
        return Gesture.NONE
    key = tuple(int(bool(f)) for f in fingers)
    if key in _EXACT:
        return _EXACT[key]
    if sum(key) >= 4:  # tolerate one misdetected finger
        return Gesture.OPEN_PALM
    return Gesture.NONE


def resolve_hand_role(hand_type: str, flip: bool = False) -> HandRole | None:
    """Map a detector handedness label ('Left'/'Right') to a HandRole."""
    low = hand_type.strip().lower()
    if low == "left":
        role = HandRole.LEFT
    elif low == "right":
        role = HandRole.RIGHT
    else:
        return None
    if flip:
        return HandRole.RIGHT if role == HandRole.LEFT else HandRole.LEFT
    return role


def classify_hands(
    hands_fingers: Sequence[tuple[HandRole | None, Sequence[int]]],
) -> dict[HandRole, Gesture]:
    """Classify up to two hands into a mapping of {HandRole: Gesture}."""
    result: dict[HandRole, Gesture] = {HandRole.LEFT: Gesture.NONE, HandRole.RIGHT: Gesture.NONE}
    seen: set[HandRole] = set()
    for role, fingers in hands_fingers:
        if role is None or role in seen:
            continue
        seen.add(role)
        result[role] = classify(fingers)
    return result


class Stabilizer:
    """Debounce raw per-frame gestures.

    A new gesture becomes 'stable' only after it has been seen for
    `required` consecutive frames. Returning to NONE (no hand / unknown)
    uses `none_required`, which acts as a safety release timer.
    """

    def __init__(self, required: int = 3, none_required: int = 5):
        if required < 1 or none_required < 1:
            raise ValueError("frame counts must be >= 1")
        self.required = required
        self.none_required = none_required
        self._stable: Gesture | str = Gesture.NONE
        self._candidate: Gesture | str = Gesture.NONE
        self._count = 0

    @property
    def stable(self) -> Gesture | str:
        return self._stable

    def update(self, raw: Gesture | str) -> Gesture | str:
        if raw == self._stable:
            self._candidate, self._count = raw, 0
            return self._stable
        if raw == self._candidate:
            self._count += 1
        else:
            self._candidate, self._count = raw, 1
        needed = self.none_required if raw == Gesture.NONE else self.required
        if self._count >= needed:
            self._stable = raw
            self._candidate, self._count = raw, 0
        return self._stable

    def reset(self) -> None:
        self._stable = self._candidate = Gesture.NONE
        self._count = 0


class MultiHandStabilizer:
    """Independent Stabilizer instances per HandRole."""

    def __init__(self, required: int = 3, none_required: int = 5) -> None:
        self._stabilizers: dict[HandRole, Stabilizer] = {
            HandRole.LEFT: Stabilizer(required, none_required),
            HandRole.RIGHT: Stabilizer(required, none_required),
        }

    @property
    def stable(self) -> dict[HandRole, Gesture | str]:
        return {role: stab.stable for role, stab in self._stabilizers.items()}

    def update(self, raw: Mapping[HandRole, Gesture | str]) -> dict[HandRole, Gesture | str]:
        return {
            role: stab.update(raw.get(role, Gesture.NONE))
            for role, stab in self._stabilizers.items()
        }

    def reset(self) -> None:
        for stab in self._stabilizers.values():
            stab.reset()
