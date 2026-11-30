"""Mouse backend protocol and implementations (zero OpenCV imports)."""
from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Sequence
from enum import Enum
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


class CursorMapper:
    """Maps camera-space index finger coordinates to smoothed screen coordinates."""

    def __init__(
        self,
        screen_size: tuple[int, int],
        *,
        smoothing: float = 0.35,
        sensitivity: float = 1.2,
        frame_padding: float = 0.15,
        dead_zone_px: float = 2.0,
    ) -> None:
        if not 0.0 < smoothing <= 1.0:
            raise ValueError("smoothing must be in (0, 1]")
        if sensitivity <= 0.0:
            raise ValueError("sensitivity must be > 0")
        if not 0.0 <= frame_padding < 0.45:
            raise ValueError("frame_padding must be in [0, 0.45)")
        self.screen_w, self.screen_h = screen_size
        self.smoothing = smoothing
        self.sensitivity = sensitivity
        self.frame_padding = frame_padding
        self.dead_zone_px = max(0.0, dead_zone_px)
        self._smoothed: tuple[float, float] | None = None
        self._last_sent: tuple[int, int] | None = None

    def reset(self) -> None:
        self._smoothed = None
        self._last_sent = None

    def map_point(self, fx: float, fy: float, frame_w: int, frame_h: int) -> tuple[int, int] | None:
        """Transform a camera coordinate into a smoothed screen position or None if inside dead zone."""
        if frame_w <= 0 or frame_h <= 0:
            return None
        pad_x = frame_w * self.frame_padding
        pad_y = frame_h * self.frame_padding
        span_x = max(1.0, frame_w - 2.0 * pad_x)
        span_y = max(1.0, frame_h - 2.0 * pad_y)

        nx = (fx - pad_x) / span_x
        ny = (fy - pad_y) / span_y
        nx = 0.5 + (nx - 0.5) * self.sensitivity
        ny = 0.5 + (ny - 0.5) * self.sensitivity
        nx = max(0.0, min(1.0, nx))
        ny = max(0.0, min(1.0, ny))

        tx = nx * max(0, self.screen_w - 1)
        ty = ny * max(0, self.screen_h - 1)

        if self._smoothed is None:
            sx, sy = tx, ty
        else:
            alpha = self.smoothing
            sx = alpha * tx + (1.0 - alpha) * self._smoothed[0]
            sy = alpha * ty + (1.0 - alpha) * self._smoothed[1]
        self._smoothed = (sx, sy)

        ix, iy = clamp_coords(sx, sy, self.screen_w, self.screen_h)
        if (
            self._last_sent is not None
            and math.hypot(ix - self._last_sent[0], iy - self._last_sent[1]) < self.dead_zone_px
        ):
            return None
        self._last_sent = (ix, iy)
        return ix, iy


class PinchState(str, Enum):
    IDLE = "IDLE"
    PINCH_PENDING = "PINCH_PENDING"
    DRAGGING = "DRAGGING"


def _lm_dist(a: Sequence[float], b: Sequence[float]) -> float:
    dx = float(a[0]) - float(b[0])
    dy = float(a[1]) - float(b[1])
    dz = (float(a[2]) - float(b[2])) if (len(a) > 2 and len(b) > 2) else 0.0
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def normalized_pinch_ratios(lm_list: Sequence[Sequence[float]]) -> tuple[float, float] | None:
    """Return palm-normalized (thumb-index, thumb-middle) distance ratios."""
    if len(lm_list) != 21:
        return None
    palm_scale = _lm_dist(lm_list[0], lm_list[9])
    if palm_scale <= 1e-6:
        return None
    idx_ratio = _lm_dist(lm_list[4], lm_list[8]) / palm_scale
    mid_ratio = _lm_dist(lm_list[4], lm_list[12]) / palm_scale
    return idx_ratio, mid_ratio


class MouseController:
    """Translates 21-point hand landmarks into cursor movement and pinch clicks."""

    def __init__(
        self,
        backend: MouseBackend,
        *,
        smoothing: float = 0.35,
        sensitivity: float = 1.2,
        frame_padding: float = 0.15,
        dead_zone_px: float = 2.0,
        pinch_threshold: float = 0.25,
        drag_threshold_ms: int = 300,
        pinch_stable_frames: int = 2,
        right_click_cooldown_ms: int = 400,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.backend = backend
        self.mapper = CursorMapper(
            backend.screen_size(),
            smoothing=smoothing,
            sensitivity=sensitivity,
            frame_padding=frame_padding,
            dead_zone_px=dead_zone_px,
        )
        self.pinch_threshold = pinch_threshold
        self.drag_threshold_s = max(0, drag_threshold_ms) / 1000.0
        self.pinch_stable_frames = max(1, pinch_stable_frames)
        self.right_click_cooldown_s = max(0, right_click_cooldown_ms) / 1000.0
        self._clock = clock

        self.pinch_state = PinchState.IDLE
        self._left_count = 0
        self._right_count = 0
        self._pinch_start = 0.0
        self._last_right_click = -1e9

    def update(self, lm_list: Sequence[Sequence[float]] | None, frame_size: tuple[int, int]) -> str:
        """Process one frame of landmarks; return current mouse status label."""
        if not lm_list or len(lm_list) != 21:
            self.release_all()
            return "NONE"

        ratios = normalized_pinch_ratios(lm_list)
        if ratios is not None:
            idx_ratio, mid_ratio = ratios
            self._update_pinch(idx_ratio, mid_ratio)

        # Freeze pointer briefly during click recognition to prevent click-drift
        if self.pinch_state != PinchState.PINCH_PENDING:
            pos = self.mapper.map_point(float(lm_list[8][0]), float(lm_list[8][1]), *frame_size)
            if pos is not None:
                self.backend.move_to(*pos)
        return self.pinch_state.value

    def _update_pinch(self, idx_ratio: float, mid_ratio: float) -> None:
        now = self._clock()
        left_pinched = idx_ratio < self.pinch_threshold
        right_pinched = (not left_pinched) and (mid_ratio < self.pinch_threshold)

        if left_pinched:
            self._left_count += 1
            self._right_count = 0
            if self.pinch_state == PinchState.IDLE and self._left_count >= self.pinch_stable_frames:
                self.pinch_state = PinchState.PINCH_PENDING
                self._pinch_start = now
            elif (
                self.pinch_state == PinchState.PINCH_PENDING
                and (now - self._pinch_start) >= self.drag_threshold_s
            ):
                self.pinch_state = PinchState.DRAGGING
                self.backend.mouse_down()
        else:
            self._left_count = 0
            if self.pinch_state == PinchState.PINCH_PENDING:
                self.backend.click()
                self.pinch_state = PinchState.IDLE
            elif self.pinch_state == PinchState.DRAGGING:
                self.backend.mouse_up()
                self.pinch_state = PinchState.IDLE

            if right_pinched:
                self._right_count += 1
                if (
                    self._right_count >= self.pinch_stable_frames
                    and (now - self._last_right_click) >= self.right_click_cooldown_s
                ):
                    self.backend.right_click()
                    self._last_right_click = now
                    self._right_count = 0
            else:
                self._right_count = 0

    def release_all(self) -> None:
        """Release any active drag state and reset smoothing/pinch counters."""
        if self.pinch_state == PinchState.DRAGGING:
            self.backend.mouse_up()
        self.pinch_state = PinchState.IDLE
        self._left_count = 0
        self._right_count = 0
        self.mapper.reset()
