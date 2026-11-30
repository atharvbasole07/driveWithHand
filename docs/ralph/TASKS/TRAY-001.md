# TRAY-001: Implement System Tray Icon and Menu

## 1. Task ID
`TRAY-001`

## 2. Title
Create system tray manager (`gesturedrive/tray.py`) and `--tray` CLI mode

## 3. Objective
Allow GestureDrive to run unobtrusively in the system tray with a status-colored icon (running/paused/stopped) and a right-click menu to Start, Stop, Pause/Resume, switch profiles, open the GUI, or Exit cleanly.

## 4. Context
`FR-15` enables background usage without keeping a console or OpenCV preview window in front of games or presentations. Reuses `app.run_session()` and `config.list_profiles()`.

## 5. Dependencies
- `GUI-006`

## 6. Files/Areas Likely to Change
- New: `gesturedrive/tray.py`
- Modify: `gesturedrive/app.py` (add `--tray` flag)
- Modify: `requirements.txt` (add `pystray>=0.19`, `Pillow>=10.0`)

## 7. Implementation Requirements
- Implement `TrayManager` in `gesturedrive/tray.py` using `pystray` and `Pillow` (`ImageDraw` generating crisp green/amber/red status icons in memory — zero external asset files required).
- Build dynamic `pystray.Menu`: Start, Stop, Pause/Resume, separator, Profiles submenu (`list_profiles()`), Open GUI (optional callback), Exit.
- Update tray icon image & tooltip (`"GestureDrive - Running (hill_climb_racing)"`) when status changes.
- Switching profiles while running restarts `run_session()` cleanly (releasing held keys first).
- Clicking Exit sets `stop_event`, waits for engine thread join, stops `pystray.Icon`, and guarantees `release_all()`.
- Add `--tray` option in `app.py` (lazy-importing `tray.py`; missing `pystray`/`Pillow` yields clear error message).

## 8. Acceptance Criteria
- [ ] `python -m gesturedrive --tray` launches a tray icon without opening a preview window by default (`show_preview=False` override in tray mode unless configured otherwise).
- [ ] Right-click menu controls Start, Stop, Pause/Resume, Profile switching, and Exit.
- [ ] Tray icon color accurately reflects Stopped / Running / Paused states.
- [ ] Exit stops engine thread and leaves zero keys held down.

## 9. Test Requirements
- Basic unit checks for icon image generation and `--tray` CLI arg parsing (full mocked suite in `TRAY-003`).

## 10. Edge Cases
- Missing `pystray` or `Pillow` -> friendly error message.
- Headless Linux WM without system tray support.
- Switching profile while engine is paused or actively holding a key.

## 11. Constraints
- Keep `tray.py` free of OpenCV imports.
- Generate icons programmatically with Pillow so PyInstaller packaging needs no extra icon files.

## 12. Definition of Done
- `gesturedrive/tray.py`, `--tray` CLI flag, and `requirements.txt` updated.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
