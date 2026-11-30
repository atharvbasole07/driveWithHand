# TRAY-002: Implement Configurable Global Hotkey Toggle

## 1. Task ID
`TRAY-002`

## 2. Title
Implement OS-wide global hotkey toggle (`pynput`) for pause/resume

## 3. Objective
Register a configurable global hotkey (default `"<ctrl>+<shift>+g"`) via `pynput.keyboard.GlobalHotKeys` so users can pause/resume gesture recognition from inside any focused game or presentation app.

## 4. Context
Preview `p` key only works when the OpenCV window is focused (`FR-009`) and doesn't work in `--tray` or `--no-preview` modes (W-1). Global hotkey completes `FR-15`.

## 5. Dependencies
- `TRAY-001`
- `CORE-002`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/config.py` (add `global_hotkey: str = "<ctrl>+<shift>+g"` to `Settings` + validation)
- Modify: `config/default.json` (add `"global_hotkey": "<ctrl>+<shift>+g"`)
- Modify: `gesturedrive/tray.py` (add `HotkeyListener` wrapper & integrate with `TrayManager`)
- Modify: `requirements.txt` (add `pynput>=1.7`)
- Modify: `tests/test_config.py`

## 7. Implementation Requirements
- Add `global_hotkey: str = "<ctrl>+<shift>+g"` to `Settings` and `config/default.json`; validate non-empty string in `Settings.validate()`.
- Wrap `pynput.keyboard.GlobalHotKeys` in a safe `start()` / `stop()` helper in `tray.py` with debounce (e.g., 250 ms) against key-repeat triggers.
- Triggering the hotkey toggles `pause_event`, updates tray icon/tooltip, and guarantees held keys are released immediately when pausing.
- Catch `pynput` hook registration failures (`Exception`) with a clear warning log (do not crash tray mode if OS blocks global hooks).
- Cleanly stop hotkey listener on exit.

## 8. Acceptance Criteria
- [ ] Global hotkey pauses and resumes recognition even when another window (game/browser) is focused.
- [ ] Held keys release immediately when paused via global hotkey.
- [ ] `global_hotkey` is configurable via `config/default.json` and validated by `Settings`.
- [ ] Hook failure logs a warning without crashing.

## 9. Test Requirements
- Add `Settings` validation test for `global_hotkey` in `tests/test_config.py` (ensure `test_default_settings_load` passes).
- Mocked hotkey listener tests added here or in `TRAY-003`.

## 10. Edge Cases
- Invalid `pynput` hotkey syntax in `config/default.json`.
- Holding the hotkey down firing repeated OS key events (debounce).
- Windows UAC elevation blocking global hooks when an elevated game is focused (document in logs/docs).

## 11. Constraints
- Do not break existing `config/default.json` tests.
- Clean listener shutdown required so Python exits cleanly.

## 12. Definition of Done
- `global_hotkey` added to `Settings` and `config/default.json`, `GlobalHotKeys` integrated in `tray.py`.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
