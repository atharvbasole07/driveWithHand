# Development Guide: How to Work on GestureDrive

## 1. Setup (Once)

```bash
# Python 3.9-3.12 (Windows primary; MediaPipe 0.10.14 wheel availability)
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux

pip install -r requirements-dev.txt
pytest                            # all unit tests should pass
ruff check .                      # linter should pass cleanly
python -m gesturedrive --dry-run  # live camera test, no real key presses
```

## 2. Ralph Loop Execution Workflow

All remaining work is tracked in [`docs/ralph/TASK_INDEX.md`](ralph/TASK_INDEX.md) and [`docs/ralph/EXECUTION_PLAN.md`](ralph/EXECUTION_PLAN.md).

### Per-Task Iteration Steps
1. Read the task file in `docs/ralph/TASKS/<TASK-ID>.md`.
2. Verify all dependencies in `docs/ralph/PROGRESS.md` are `DONE`.
3. Inspect the target source and test files.
4. Create/switch to a feature branch from `develop`: `git checkout -b feat/<task-id>-<slug>`. *(Never work directly on `main`.)*
5. Write or update unit tests first where applicable.
6. Implement **only** the current task — do not bundle unrelated changes.
7. Run `pytest` and `ruff check .` (fix all failures; never bypass tests).
8. Verify every Acceptance Criterion and Definition of Done item.
9. Review `git diff` (ensure no secrets, `.env` files, or unrelated edits).
10. Update `docs/ralph/PROGRESS.md` and `docs/ralph/TASK_INDEX.md`.
11. Commit cleanly: `feat(<TASK-ID>): <short summary>`.

## 3. Common Tasks

### Add a New Game Profile (No Code)
1. Copy `profiles/hill_climb_racing.json` to `profiles/<game>.json`.
2. Edit `name`, `description`, and `bindings` (`"hold"` for continuous keys, `"tap"` for single presses).
3. Run `python -m gesturedrive --list-profiles` to confirm it appears.
4. Test with `python -m gesturedrive -p <game> --dry-run`, then against the target app.

### Add a New Built-in Gesture
1. Add the member to `Gesture` in `gesturedrive/gestures.py`.
2. Add its 5-finger tuple to `_EXACT` (or update `classify()`).
3. Add test cases in `tests/test_gestures.py`.
4. Update the gesture table in `docs/PRD.md`.

### Tune Performance or Accuracy
| Symptom | Setting |
|---|---|
| Low FPS | `process_every: 2`, lower `frame_width`/`frame_height`, `show_preview: false` |
| Flickering actions | Raise `stable_frames` (4–5) |
| Controls feel laggy | Lower `stable_frames` (2) |
| Hand not detected | Better front lighting, plain background, lower `detection_confidence` (0.6) |
| Thumb logic inverted | Set `flip_handedness: true` |
| Wrong camera | `--camera 1` |
| Accidental taps | Raise `tap_cooldown_ms` |

## 4. Testing Strategy

| Level | Scope | Command |
|---|---|---|
| Unit & Integration (hardware-free) | `gestures`, `config`, `controller`, `calibration`, `recorder`, `mouse`, mocked `camera`/`app`/`gui`/`tray`/`two_hand`/`integration` | `pytest --cov=gesturedrive --cov-report=term-missing` |
| Lint | Style & imports across repo (`line-length = 110`) | `ruff check .` |
| Packaging Smoke | Build `dist/GestureDrive.exe` and verify `--version`, `--list-profiles`, error exit codes | `python scripts/build.py` |
| Manual | Live camera, lighting, real game/GUI/tray/mouse, no stuck inputs | Checklist below |

### Manual Test Checklist
- [ ] Camera opens; HUD shows ≥ 20 FPS (`python -m gesturedrive --dry-run`)
- [ ] Each gesture shows the expected name in the HUD
- [ ] Hold and tap bindings switch cleanly with zero stuck keys
- [ ] Hand leaves frame: held key releases within ~0.3 s
- [ ] `p` pauses and releases keys; `p` again resumes
- [ ] `q` and `Ctrl+C` leave no key held down
- [ ] Invalid profile or setting returns exit code `2` with a clear message
- [ ] `--gui`: profile selection, settings save/reset, key remapping, Start/Stop/Pause, Calibration Wizard, Custom Gestures Record/Test/Delete
- [ ] `--tray`: icon state badge (green/yellow/red), profile switching, global hotkey (`<ctrl>+<shift>+g`) pause/resume, clean Exit
- [ ] Two-hand (`-p racing_two_hand --dry-run`): left/right hands tracked independently without releasing the opposite hand
- [ ] Mouse control (`-p mouse_control --dry-run`): smooth cursor movement, quick pinch click, sustained pinch drag + release on pause/hand loss

## 5. Coding Standards
- Type hints on public functions; concise docstrings.
- Keep pure-logic modules (`gestures.py`, `config.py`, `controller.py`, `calibration.py`, `recorder.py`, `mouse.py`) free of OpenCV/MediaPipe imports.
- No magic numbers in the main loop — expose tunable values in `Settings`.
- Never send real OS keystrokes or mouse clicks in tests — inject fake/dry-run backends.
- Use `logging`, not `print` (except `--list-profiles` CLI output).

## 6. Packaging a Windows Executable

Build and verify the standalone single-file executable using the version-controlled spec and build script:

```bash
pip install -r requirements-dev.txt
python scripts/build.py
# result: dist/GestureDrive.exe (~143 MB) + automated smoke tests
```

Manual equivalent:
```bash
pyinstaller GestureDrive.spec --noconfirm
```

### Troubleshooting & Distribution Notes
- **MediaPipe asset errors (`FileNotFoundError`):** `GestureDrive.spec` uses `collect_data_files("mediapipe")` so `.tflite` and `.binarypb` models bundle into `sys._MEIPASS`. Always build from `GestureDrive.spec` rather than a bare `pyinstaller run.py`.
- **Locked `dist/GestureDrive.exe`:** Close any running `GestureDrive.exe` process before rebuilding.
- **Antivirus / Windows SmartScreen:** Unsigned `--onefile` PyInstaller binaries can trigger false-positive Defender or SmartScreen warnings. Code-signing the executable resolves this for public releases.
- **macOS / Linux:** `scripts/build.py` outputs `dist/GestureDrive`; test on the target OS since PyInstaller builds are platform-specific.

## 7. Release Checklist
- [ ] All milestone tasks in `docs/ralph/PROGRESS.md` marked `DONE`
- [ ] `pytest` and `ruff check .` pass with zero errors
- [ ] Manual checklist passes on live webcam
- [ ] Version bumped in `gesturedrive/__init__.py` and `pyproject.toml`
- [ ] `.exe` built and smoke-tested on a clean Windows environment
- [ ] Docs updated and git tagged `vX.Y.Z`
