"""Translate stable gestures into keyboard events via a swappable backend."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Protocol

from .config import Profile
from .gestures import Gesture, HandRole

log = logging.getLogger(__name__)


class KeyBackend(Protocol):
    def key_down(self, key: str) -> None: ...
    def key_up(self, key: str) -> None: ...


class PyAutoGUIBackend:
    """Real keyboard output. pyautogui is imported lazily (keeps tests light)."""

    def __init__(self) -> None:
        import pyautogui

        pyautogui.PAUSE = 0
        pyautogui.FAILSAFE = False
        self._pg = pyautogui

    def key_down(self, key: str) -> None:
        self._pg.keyDown(key)

    def key_up(self, key: str) -> None:
        self._pg.keyUp(key)


class DryRunBackend:
    """Logs key events instead of sending them. Safe for testing gestures."""

    def key_down(self, key: str) -> None:
        log.info("[dry-run] key down: %s", key)

    def key_up(self, key: str) -> None:
        log.info("[dry-run] key up:   %s", key)


class KeyController:
    def __init__(
        self,
        profile: Profile,
        backend: KeyBackend,
        tap_cooldown_ms: int = 300,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.profile = profile
        self.backend = backend
        self.tap_cooldown = tap_cooldown_ms / 1000.0
        self._clock = clock
        self._active: dict[HandRole | None, Gesture | str] = {}
        self._held: dict[HandRole | None, str | None] = {}
        self._key_refcounts: dict[str, int] = {}
        self._last_taps: dict[tuple[HandRole | None, str], float] = {}

    @property
    def active(self) -> Gesture | str:
        """Return active gesture for single-hand mode (or NONE)."""
        return self._active.get(None, Gesture.NONE)

    def active_for(self, hand_role: HandRole | None) -> Gesture | str:
        """Return active gesture for the specified hand slot."""
        return self._active.get(hand_role, Gesture.NONE)

    def apply(self, gesture: Gesture | str, hand_role: HandRole | None = None) -> None:
        """Call every frame with the stable gesture; acts only on change."""
        if gesture == self._active.get(hand_role, Gesture.NONE):
            return
        self._release_held(hand_role)
        self._active[hand_role] = gesture
        gesture_name = gesture.name if isinstance(gesture, Gesture) else str(gesture)
        binding = self.profile.get_binding(gesture_name, hand_role)
        if binding is None:
            return
        if binding.mode == "hold":
            count = self._key_refcounts.get(binding.key, 0)
            if count == 0:
                self.backend.key_down(binding.key)
            self._key_refcounts[binding.key] = count + 1
            self._held[hand_role] = binding.key
        else:  # tap
            now = self._clock()
            tap_key = (hand_role, gesture_name)
            last_tap = self._last_taps.get(tap_key, -1e9)
            if now - last_tap >= self.tap_cooldown:
                self.backend.key_down(binding.key)
                self.backend.key_up(binding.key)
                self._last_taps[tap_key] = now

    def release_hand(self, hand_role: HandRole | None) -> None:
        """Release any held key for a single hand slot."""
        self._release_held(hand_role)
        self._active[hand_role] = Gesture.NONE

    def release_all(self) -> None:
        """Release held keys across all hand slots."""
        for role in list(self._held.keys()):
            self._release_held(role)
        for role in list(self._active.keys()):
            self._active[role] = Gesture.NONE

    def _release_held(self, hand_role: HandRole | None) -> None:
        key = self._held.get(hand_role)
        if key is not None:
            self._held[hand_role] = None
            remaining = self._key_refcounts.get(key, 1) - 1
            if remaining <= 0:
                self._key_refcounts.pop(key, None)
                self.backend.key_up(key)
            else:
                self._key_refcounts[key] = remaining
