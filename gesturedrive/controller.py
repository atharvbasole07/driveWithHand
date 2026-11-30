"""Translate stable gestures into keyboard events via a swappable backend."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Protocol

from .config import Profile
from .gestures import Gesture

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
        self.active = Gesture.NONE
        self._held: str | None = None
        self._last_taps: dict[str, float] = {}

    def apply(self, gesture: Gesture) -> None:
        """Call every frame with the stable gesture; acts only on change."""
        if gesture == self.active:
            return
        self._release_held()
        self.active = gesture
        binding = self.profile.bindings.get(gesture.name)
        if binding is None:
            return
        if binding.mode == "hold":
            self.backend.key_down(binding.key)
            self._held = binding.key
        else:  # tap
            now = self._clock()
            last_tap = self._last_taps.get(gesture.name, -1e9)
            if now - last_tap >= self.tap_cooldown:
                self.backend.key_down(binding.key)
                self.backend.key_up(binding.key)
                self._last_taps[gesture.name] = now

    def release_all(self) -> None:
        self._release_held()
        self.active = Gesture.NONE

    def _release_held(self) -> None:
        if self._held is not None:
            self.backend.key_up(self._held)
            self._held = None
