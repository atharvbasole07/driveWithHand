# CORE-001: Add Unit Tests for CLI, HUD, Camera, and DryRunBackend

## 1. Task ID
`CORE-001`

## 2. Title
Add unit tests for CLI (`app.py`), HUD (`draw_hud`), `ThreadedCamera`, and `DryRunBackend`

## 3. Objective
Eliminate `NEEDS_REVIEW` status on `FR-001`, `FR-002`, `FR-009`, `FR-010`, and `FR-012` by adding hardware-free automated unit tests for `app.py`, `camera.py`, and `DryRunBackend`.

## 4. Context
The implementation audit revealed 25 existing unit tests cover `gestures.py`, `config.py`, and `KeyController`, while `app.py`, `camera.py`, and `DryRunBackend` have zero test coverage, and `tests/` lacks `__init__.py` and `conftest.py`.

## 5. Dependencies
- `AUDIT-000` (DONE)

## 6. Files/Areas Likely to Change
- New: `tests/__init__.py`
- New: `tests/conftest.py` (shared fake camera/detector/backend fixtures)
- New: `tests/test_camera.py`
- New: `tests/test_app.py`
- Modify: `tests/test_controller.py` (add `DryRunBackend` logging test)
- Modify: `requirements-dev.txt` (add `pytest-cov>=4.1` if appropriate)

## 7. Implementation Requirements
- Create `tests/conftest.py` with reusable fake `VideoCapture`, `HandDetector`, and `FakeBackend` fixtures.
- In `tests/test_camera.py`: mock `cv2.VideoCapture` to test `opened`, `start()`, newest-frame overwrite when producer outpaces `read()`, `read(timeout=...)` returning `None` on timeout, `alive` becoming `False` on `cap.read()` failure, and `stop()` releasing capture.
- In `tests/test_app.py`: test `parse_args()` defaults and overrides (`-p`, `-c`, `--camera`, `--dry-run`, `--no-preview`, `--list-profiles`, `-v`), `main()` `--list-profiles` output & exit `0`, `main()` returning exit code `2` on `ConfigError`, `main()` returning `1` when camera fails to open, and `draw_hud()` rendering without raising exceptions on a blank NumPy frame.
- In `tests/test_controller.py`: test `DryRunBackend.key_down()` / `key_up()` emits expected log records via `caplog`.

## 8. Acceptance Criteria
- [ ] `tests/test_camera.py` and `tests/test_app.py` pass without a webcam or GUI display.
- [ ] All 5 `NEEDS_REVIEW` FRs have automated test assertions covering their behavior.
- [ ] `pytest` and `ruff check .` pass with zero errors.

## 9. Test Requirements
- Run full `pytest` suite; verify all existing 25 tests plus new tests pass.
- No hardware, real webcam, or real OS keystrokes invoked.

## 10. Edge Cases
- `ThreadedCamera.read()` called after camera thread exits (`ok=False`).
- `parse_args(["--camera", "2", "--no-preview", "--dry-run"])` overriding `Settings`.
- `draw_hud()` called with `paused=True`, `dry_run=True`, and `fps=0.0`.

## 11. Constraints
- Do not modify production logic in `app.py` or `camera.py` unless strictly required for testability (refactor is deferred to `CORE-003`).
- Keep `gestures.py`, `config.py`, `controller.py` free of OpenCV imports.

## 12. Definition of Done
- `tests/__init__.py`, `tests/conftest.py`, `tests/test_camera.py`, `tests/test_app.py` created and `test_controller.py` updated.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
