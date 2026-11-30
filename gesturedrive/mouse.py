"""Mouse backend protocol and implementations (zero OpenCV imports)."""
from __future__ import annotations

import logging
from typing import Protocol

log = logging.getLogger(__name__)


def clamp_coords(x: float, y: float, width: int, height: int) -> tuple[int, int]:
    """Clamp floating-point screen coordinates inside [0, width - 1] x [0, height - 1]."""
    max_x = max(0, width - 1)
    max_y = max(0, height - 1)
    cx = max(0, min(max_x, round(x)))
    cy = max(0, min(max_y, round(y)))
    return cx, cy


class MouseBackend(Protocol):
    def screen_size(self) -> tuple[int, int]: ...
    def move_to(self, x: int, y: int) -> None: ...
    def click(self) -> None: ...
    def right_click(self) -> None: ...
    def mouse_down(self) -> None: ...
    def mouse_up(self) -> None: ...
    def scroll(self, amount: int) -> None: ...


class PyAutoGUIMouseBackend:
    """Real OS mouse output. pyautogui is imported lazily to keep tests lightweight."""

    def __init__(self) -> None:
        import pyautogui

        pyautogui.PAUSE = 0
        pyautogui.FAILSAFE = False
        self._pg = pyautogui
        w, h = self._pg.size()
        self._size = (int(w), int(h))
        self._down = False

    def screen_size(self) -> tuple[int, int]:
        return self._size

    def move_to(self, x: int, y: int) -> None:
        cx, cy = clamp_coords(x, y, *self._size)
        self._pg.moveTo(cx, cy)

    def click(self) -> None:
        self._pg.click()

    def right_click(self) -> None:
        self._pg.rightClick()

    def mouse_down(self) -> None:
        if not self._down:
            self._pg.mouseDown()
            self._down = True

    def mouse_up(self) -> None:
        if self._down:
            self._pg.mouseUp()
            self._down = False

    def scroll(self, amount: int) -> None:
        self._pg.scroll(amount)


class DryRunMouseBackend:
    """Logs mouse events instead of moving/clicking the real OS cursor."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self._size = (width, height)
        self._down = False

    def screen_size(self) -> tuple[int, int]:
        return self._size

    def move_to(self, x: int, y: int) -> None:
        cx, cy = clamp_coords(x, y, *self._size)
        log.info("[dry-run] mouse move: (%d, %d)", cx, cy)

    def click(self) -> None:
        log.info("[dry-run] mouse click")

    def right_click(self) -> None:
        log.info("[dry-run] mouse right_click")

    def mouse_down(self) -> None:
        if not self._down:
            self._down = True
            log.info("[dry-run] mouse down")

    def mouse_up(self) -> None:
        if self._down:
            self._down = False
            log.info("[dry-run] mouse up")

    def scroll(self, amount: int) -> None:
        log.info("[dry-run] mouse scroll: %d", amount)
