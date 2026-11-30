# MOUSE-003: Pinch Gesture Click, Drag, and Right-Click Detection

## 1. Task ID
`MOUSE-003`

## 2. Title
Implement normalized pinch state machine for left-click, drag, and right-click

## 3. Objective
Detect palm-normalized thumb-to-index pinch (`landmarks 4 & 8`) for left-click and sustained drag, and thumb-to-middle pinch (`landmarks 4 & 12`) for right-click, with guaranteed button release on pause/hand loss.

## 4. Context
Cursor control requires click and drag actions without interrupting pointer tracking. Measuring normalized Euclidean distance in landmark space is scale-invariant across camera distances.

## 5. Dependencies
- `MOUSE-002`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/mouse.py`

## 7. Implementation Requirements
- Compute palm-normalized distance (`dist(4, 8) / palm_scale` and `dist(4, 12) / palm_scale`, guarding `palm_scale == 0`).
- Debounce pinch engagement over consecutive frames (`pinch_stable_frames`, default `2`).
- State machine (`IDLE` -> `PINCH_PENDING` -> `DRAGGING`):
  - Release before `drag_threshold_ms` (default `300 ms`) -> `backend.click()`.
  - Held past `drag_threshold_ms` -> `backend.mouse_down()`, stay dragging while moving cursor, release -> `backend.mouse_up()`.
  - Thumb-middle pinch with cooldown -> `backend.right_click()`.
- `MouseController.release_all()` MUST call `backend.mouse_up()` if currently dragging and reset state (same safety contract as `KeyController.release_all()`!).

## 8. Acceptance Criteria
- [ ] Quick thumb-index pinch dispatches single left click.
- [ ] Sustained pinch dispatches `mouse_down`, tracks cursor, and dispatches `mouse_up` on release.
- [ ] Thumb-middle pinch dispatches single right click with cooldown.
- [ ] `release_all()` guarantees `mouse_up()` if hand disappears or user pauses mid-drag.

## 9. Test Requirements
- Deterministic tests using injected `clock` callable (matching `KeyController` pattern!) covering click, drag, right-click, cooldown, and mid-drag `release_all()`.

## 10. Edge Cases
- Pinching while cursor slightly moves (consider freezing cursor briefly on `PINCH_PENDING` to avoid click-drift!).
- Hand disappears while `DRAGGING` -> must emit `mouse_up()` after `no_hand_release_frames`.
- Zero palm width in degenerate landmarks.

## 11. Constraints
- Use injected `clock: Callable[[], float] = time.monotonic` for deterministic unit testing.

## 12. Definition of Done
- Pinch state machine and safety `release_all()` implemented in `mouse.py`.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
