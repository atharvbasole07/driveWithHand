# TRAY-003: Add Mocked System Tray and Global Hotkey Tests

## 1. Task ID
`TRAY-003`

## 2. Title
Create unit and integration tests for system tray and global hotkey (`tests/test_tray.py`)

## 3. Objective
Verify `TrayManager`, menu callbacks, dynamic status icons, profile switching, and `HotkeyListener` lifecycle completely headlessly via mocked `pystray` and `pynput`.

## 4. Context
System tray icons and OS keyboard hooks cannot be exercised directly in headless CI environments.

## 5. Dependencies
- `TRAY-002`

## 6. Files/Areas Likely to Change
- New: `tests/test_tray.py`

## 7. Implementation Requirements
- Mock `pystray` (`Icon`, `Menu`, `MenuItem`) and `pynput.keyboard.GlobalHotKeys` via `monkeypatch`.
- Test menu item construction including dynamic `list_profiles()` submenu.
- Test Start, Stop, Pause/Resume, Profile Switch, and Exit callbacks with mocked `run_session`.
- Test status icon pixel/color differences across Stopped, Running, and Paused states.
- Test `HotkeyListener` start, toggle debounce, exception handling on invalid/blocked hotkey, and clean `stop()`.
- Verify `gesturedrive/tray.py` contains zero OpenCV imports.

## 8. Acceptance Criteria
- [ ] `pytest tests/test_tray.py` passes completely headlessly.
- [ ] ≥ 85% coverage on `gesturedrive/tray.py`.
- [ ] `ruff check .` passes cleanly.

## 9. Test Requirements
- This task is the dedicated test suite for `FR-15`.

## 10. Edge Cases
- Profile switch triggered while engine is paused vs running.
- Repeated hotkey triggers inside debounce window.
- Cleanup verification after simulated exit.

## 11. Constraints
- No real system tray icon or OS keyboard hook created during pytest runs.

## 12. Definition of Done
- `tests/test_tray.py` passes cleanly alongside full `pytest` suite.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
