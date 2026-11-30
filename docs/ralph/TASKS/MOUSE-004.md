# MOUSE-004: Mouse Profile, App Integration, and Test Suite

## 1. Task ID
`MOUSE-004`

## 2. Title
Add `profiles/mouse_control.json`, integrate mouse mode into `app.py`, and create `tests/test_mouse.py`

## 3. Objective
Wire mouse-control profiles into `config.py` and `run_session()` in `app.py`, ship `profiles/mouse_control.json`, and create comprehensive unit & integration tests in `tests/test_mouse.py`.

## 4. Context
`MOUSE-001` through `MOUSE-003` built the complete mouse backend and controller. This task connects them to the profile system and main loop without affecting keyboard profiles.

## 5. Dependencies
- `MOUSE-003`
- `CORE-002`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/config.py` (add `Profile.mode: str = "keyboard"` allowing `"keyboard"` / `"mouse"`, plus mouse settings in `Settings` + `config/default.json` with safe defaults)
- New: `profiles/mouse_control.json`
- Modify: `gesturedrive/app.py` (dispatch `MouseController` when `profile.mode == "mouse"`)
- New: `tests/test_mouse.py`
- Modify: `tests/test_config.py`

## 7. Implementation Requirements
- Extend `Profile` with optional `"mode": "keyboard" | "mouse"` (default `"keyboard"`); validate via `VALID_PROFILE_MODES`. Note: in `"mouse"` mode, `"bindings"` may be empty `{}`.
- Add mouse settings to `Settings` & `config/default.json`: `mouse_smoothing: float = 0.35`, `mouse_sensitivity: float = 1.2`, `pinch_threshold: float = 0.25`, `drag_threshold_ms: int = 300`, validated in `Settings.validate()`.
- Create `profiles/mouse_control.json` (`"mode": "mouse"`).
- In `run_session()`: when `profile.mode == "mouse"`, instantiate `DryRunMouseBackend` or `PyAutoGUIMouseBackend` and `MouseController`, passing `lmList` and frame dimensions, and calling `mouse_controller.release_all()` on pause and in `finally`.
- Create `tests/test_mouse.py` achieving ≥ 90% coverage on `mouse.py` and verifying `app.run_session()` in mouse mode with `--dry-run` and mocked landmarks.

## 8. Acceptance Criteria
- [ ] `python -m gesturedrive -p mouse_control --dry-run` runs cleanly and logs cursor/click actions.
- [ ] Keyboard profiles (`hill_climb_racing`, `slideshow`) behave 100% identically.
- [ ] Pause and exit release any held drag state (`mouse_up`).
- [ ] `pytest tests/test_mouse.py` passes with ≥ 90% coverage on `mouse.py`.

## 9. Test Requirements
- `tests/test_mouse.py` + `tests/test_config.py` tests for `"mode": "mouse"` and mouse `Settings` validation.

## 10. Edge Cases
- Invalid `Profile.mode` (e.g., `"joystick"`) -> `ConfigError`.
- Out-of-bounds `mouse_smoothing` (must be in `(0, 1]`).
- Switching between `mouse_control` and `hill_climb_racing` in GUI/Tray.

## 11. Constraints
- Maintain full backward compatibility with M1–M3 keyboard profiles and tests.

## 12. Definition of Done
- Mouse mode integrated end-to-end, `mouse_control.json` shipped, `tests/test_mouse.py` green, `ruff check .` clean.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
