# GESTURE-001: HandRole Concept and Two-Hand Detection

## 1. Task ID
`GESTURE-001`

## 2. Title
Add `HandRole`, `HandState`, and dual-hand classification/stabilization in `gestures.py`

## 3. Objective
Extend `gesturedrive/gestures.py` with `HandRole` (`LEFT`, `RIGHT`), `HandState`, and a pure multi-hand classification/stabilization helper so up to two hands can be tracked independently without breaking single-hand logic.

## 4. Context
`docs/ARCHITECTURE.md` explicitly identifies adding a `HandRole` concept as the extension point for two-hand support (`FR-16`). Currently `gestures.py` only defines `Gesture`, `classify()`, and a single `Stabilizer`.

## 5. Dependencies
- `CORE-003`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/gestures.py`
- Modify: `tests/test_gestures.py`

## 7. Implementation Requirements
- Add `HandRole(str, Enum)` with `LEFT = "left"`, `RIGHT = "right"`.
- Add `@dataclass(frozen=True) class HandState`: `role: HandRole`, `gesture: Gesture`, `fingers: tuple[int, ...]` (plus optional `landmarks` field for downstream `CAL-*`/`REC-*`).
- Add helper `resolve_hand_role(hand_type: str, mirror: bool = True, flip_handedness: bool = False) -> Optional[HandRole]` that maps cvzone's `"Left"`/`"Right"` strings cleanly.
- Add `MultiHandStabilizer` (managing independent `Stabilizer` per `HandRole`) with `update(raw: dict[HandRole, Gesture]) -> dict[HandRole, Gesture]` and `reset()`.
- Keep `classify()` and `Stabilizer` signatures and behavior 100% backward compatible.

## 8. Acceptance Criteria
- [ ] `HandRole`, `HandState`, `resolve_hand_role`, and `MultiHandStabilizer` implemented in `gestures.py`.
- [ ] Each hand debounces independently (e.g., left hand disappearing does not reset right hand's stable gesture).
- [ ] `gestures.py` retains zero OpenCV/MediaPipe imports.
- [ ] All existing `test_gestures.py` tests pass unchanged.

## 9. Test Requirements
- Add unit tests in `tests/test_gestures.py` for `HandRole`, `resolve_hand_role()` mirror/flip combinations, and `MultiHandStabilizer` with 0, 1, and 2 hands (including one hand leaving frame while the other remains steady).

## 10. Edge Cases
- Both detected hands labeled `"Left"` by MediaPipe (keep first or fallback cleanly without crashing).
- Unknown `hand_type` string (`""` or `"Unknown"`).
- `reset()` clears both left and right stabilizers.

## 11. Constraints
- Pure Python logic in `gestures.py`; no `cv2` or `mediapipe` imports.

## 12. Definition of Done
- Dual-hand primitives added to `gestures.py`.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
