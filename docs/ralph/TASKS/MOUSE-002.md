# MOUSE-002: Finger-to-Cursor Mapping with EMA Smoothing

## 1. Task ID
`MOUSE-002`

## 2. Title
Implement index-tip-to-screen coordinate mapping with active box, dead zone, and EMA smoothing

## 3. Objective
Add `CursorMapper` / `MouseController` cursor tracking to `gesturedrive/mouse.py` mapping MediaPipe index finger tip (`landmark #8`) coordinates to smooth screen cursor coordinates.

## 4. Context
Raw webcam coordinates are noisy and span the entire frame edges where hands lose tracking. Defining an inner active box in camera space, a small velocity dead zone, and Exponential Moving Average (EMA) smoothing makes cursor control comfortable and steady.

## 5. Dependencies
- `MOUSE-001`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/mouse.py`

## 7. Implementation Requirements
- Map index tip `(ix, iy)` inside configurable camera active-region margin (e.g., `[pad_x, frame_w - pad_x]` -> `[0, screen_w]`) with clamping.
- Apply sensitivity scaling and EMA filter: `smoothed = alpha * target + (1 - alpha) * prev` (configurable `smoothing` in `(0, 1]`).
- Apply pixel dead zone (`dead_zone_px`) so tiny landmark jitter when holding still does not wobble the cursor.
- Expose `MouseController.update_cursor(lm_list, frame_size)` and `reset()` (resets EMA history when hand disappears).

## 8. Acceptance Criteria
- [ ] Index tip maps smoothly across the full screen via the inner active box.
- [ ] Jitter smaller than `dead_zone_px` produces zero cursor movement.
- [ ] EMA smoothing damps high-frequency coordinate noise cleanly.
- [ ] Hand re-entering frame resets EMA cleanly without jumping from old coordinates.

## 9. Test Requirements
- Unit tests for linear active-box mapping, clamping at edges, dead zone suppression, and EMA convergence.

## 10. Edge Cases
- Hand near edge of camera frame (`x < 0` or `x > frame_w`).
- `frame_width` or `frame_height <= 0` guard.
- `smoothing = 1.0` (no smoothing) vs `0.2` (heavy smoothing).

## 11. Constraints
- Pure Python/math only; zero OpenCV imports.

## 12. Definition of Done
- Cursor mapping and EMA filter implemented in `mouse.py`.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
