# GESTURE-005: Two-Hand Comprehensive Test Suite

## 1. Task ID
`GESTURE-005`

## 2. Title
Add end-to-end two-hand and single-hand regression test suite (`tests/test_two_hand.py`)

## 3. Objective
Verify all two-hand gesture interactions, edge cases, and single-hand backward compatibility in a dedicated test suite (`tests/test_two_hand.py`).

## 4. Context
Two-hand support touches `gestures.py`, `config.py`, `controller.py`, and `app.py`. A dedicated regression & integration test file guarantees zero regressions on existing profiles (`hill_climb_racing`, `slideshow`) while exercising realistic dual-hand frame sequences.

## 5. Dependencies
- `GESTURE-004`

## 6. Files/Areas Likely to Change
- New: `tests/test_two_hand.py`

## 7. Implementation Requirements
- Simulate multi-frame webcam sequences with mocked `HandDetector` returning:
  - Left hand holding `OPEN_PALM`, right hand tapping `THUMBS_UP`.
  - Left hand disappearing (`NONE` for `no_hand_release_frames`) while right hand stays steady.
  - Both hands holding keys when pause triggers (`pause_event` or `p` key).
  - Duplicate-handedness fallback frames from MediaPipe.
- Include explicit regression tests loading `hill_climb_racing` and `slideshow` profiles through `run_session()` verifying `maxHands=1` and identical key-event logs.

## 8. Acceptance Criteria
- [ ] `tests/test_two_hand.py` passes completely without webcam hardware.
- [ ] ≥ 85% coverage across all new two-hand code paths.
- [ ] Zero regressions in existing `test_gestures.py`, `test_config.py`, `test_controller.py`.

## 9. Test Requirements
- This task is the dedicated verification & regression suite for `FR-16`.

## 10. Edge Cases
- Hand swap mid-session, single-hand visibility under two-hand profile, simultaneous pause & exit cleanup.

## 11. Constraints
- Hardware-free execution using `FakeBackend` and mocked `ThreadedCamera`/`HandDetector`.

## 12. Definition of Done
- `tests/test_two_hand.py` passes alongside full `pytest` suite and `ruff check .`.
- Ready for Human Review Checkpoint #5.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
