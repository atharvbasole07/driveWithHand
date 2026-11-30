# GestureDrive — Implementation Audit

> **Audit ID:** `AUDIT-000`
> **Date:** 2026-11-30
> **Repository Root:** `GestureDrive/`
> **Verification Method:** Full static inspection of all Python source files, tests, JSON configs, profiles, and docs. *(Note: Python/pytest is not installed on PATH in the planning environment, so runtime test execution was not performed.)*

---

## 1. Executive Summary

GestureDrive has a clean, modular **M1 Core** implementation covering single-hand webcam gesture detection, debouncing, JSON profile/settings validation, keystroke dispatch with `--dry-run`, HUD rendering, and safe key release.

| Metric | Value | Source |
|---|---|---|
| Total original PRD requirements | 19 (`FR-1` to `FR-19`) | `docs/PRD.md` (v1.0) |
| Verified `DONE` | 7 (`FR-3`, `FR-4`, `FR-5`, `FR-6`, `FR-7`, `FR-8`, `FR-11`) | Pure logic & unit-tested |
| Verified `NEEDS_REVIEW` | 5 (`FR-1`, `FR-2`, `FR-9`, `FR-10`, `FR-12`) | Implemented in `camera.py`/`app.py`, 0 automated tests |
| Verified `PARTIAL` | 1 (`FR-13`) | Docs + `run.py` + `_MEIPASS` path only; no `.spec`/build script |
| Verified `NOT_STARTED` | 6 (`FR-14` to `FR-19`) | No implementation code |
| Production modules | 7 files (`__init__.py`, `__main__.py`, `app.py`, `camera.py`, `config.py`, `controller.py`, `gestures.py`) + `run.py` | `gesturedrive/` |
| Automated test files | 3 (`test_gestures.py`, `test_config.py`, `test_controller.py`) | `tests/` (25 test cases total) |
| Critical functional bugs | 0 in single-hand core; 3 medium technical weaknesses | See Section 4 |

---

## 2. Requirement-by-Requirement Status Matrix

Every requirement from the original `docs/PRD.md` (v1.0) verified against the actual source code:

| Original ID | Final PRD ID(s) | Requirement | Priority | PRD v1.0 Status | Actual Status | Evidence & Notes |
|---|---|---|---|---|---|---|
| `FR-1` | `FR-001` | Threaded webcam capture (newest frame only) | P0 | Done | **NEEDS_REVIEW** | `gesturedrive/camera.py` (`ThreadedCamera`). Clean implementation, but 0 unit/mock tests and not run on hardware. |
| `FR-2` | `FR-002` | Detect one hand & 5 finger states via MediaPipe/cvzone | P0 | Done | **NEEDS_REVIEW** | `gesturedrive/app.py` (`HandDetector`, `fingersUp()`). Implemented, but `app.py` has 0 tests. |
| `FR-3` | `FR-003` | Classify `OPEN_PALM`, `FIST`, `POINT`, `PEACE`, `THUMBS_UP` | P0 | Done | **DONE** | `gesturedrive/gestures.py` (`Gesture`, `_EXACT`, `classify()`). 8 parametrized tests in `tests/test_gestures.py`. |
| `FR-4` | `FR-004` | Debounce gestures over N consecutive frames | P0 | Done | **DONE** | `gesturedrive/gestures.py` (`Stabilizer`). 4 tests in `tests/test_gestures.py`. |
| `FR-5` | `FR-005` | Hold and tap bindings with cooldown | P0 | Done | **DONE** | `gesturedrive/controller.py` (`KeyController.apply()`). 5 tests in `tests/test_controller.py`. Note: `_last_tap` is global rather than per-binding. |
| `FR-6` | `FR-006` | Release all held keys on hand loss, pause, exit | P0 | Done | **DONE** | `Stabilizer` (`none_required`), `app.py` pause branch (`release_all()`), `finally: controller.release_all()`. Tested via `test_release_all_frees_held_key`. |
| `FR-7` | `FR-007` | Load profiles from `profiles/*.json` via `--profile` | P0 | Done | **DONE** | `gesturedrive/config.py` (`Profile.load`, `resolve_profile_path`, `list_profiles`). 2 shipped profiles; tested in `tests/test_config.py`. |
| `FR-8` | `FR-008` | Load & validate `config/default.json` | P0 | Done | **DONE** | `gesturedrive/config.py` (`Settings.load`, `Settings.validate`, 12 fields). Tested in `tests/test_config.py`. |
| `FR-9` | `FR-009` | Pause/resume with `p`, quit with `q` | P0 | Done | **NEEDS_REVIEW** | `gesturedrive/app.py` lines 105–111. Works only when `show_preview=True` (unavailable with `--no-preview`). 0 automated tests. |
| `FR-10` | `FR-010` | HUD overlay (profile, gesture, FPS, latency) | P1 | Done | **NEEDS_REVIEW** | `gesturedrive/app.py` (`draw_hud`). Implemented, 0 automated tests. |
| `FR-11` | `FR-011` | `--dry-run` mode logging keys without sending | P1 | Done | **DONE** | `gesturedrive/controller.py` (`DryRunBackend`) + `app.py` line 55. Note: `DryRunBackend` has no dedicated unit test. |
| `FR-12` | `FR-012` | `--list-profiles`, `--camera`, `--no-preview`, `--verbose`, `--version` | P1 | Done | **NEEDS_REVIEW** | `gesturedrive/app.py` (`parse_args`, `main`). Implemented, 0 unit tests. |
| `FR-13` | `PKG-001..003` | Package as single executable with PyInstaller | P1 | Documented | **PARTIAL** | `run.py`, `sys._MEIPASS` in `config.py`, `pyinstaller>=6.0` in `requirements-dev.txt`, CLI command in `DEVELOPMENT_GUIDE.md`. Missing `.spec` file, build script, and smoke verification. |
| `FR-14` | `GUI-001..008` | Settings GUI (profile picker, sliders, key remapping) | P2 | Planned | **NOT_STARTED** | No GUI module or `customtkinter` dependency. |
| `FR-15` | `TRAY-001..003` | System-tray mode with global hotkey | P2 | Planned | **NOT_STARTED** | No tray or hotkey code. |
| `FR-16` | `GESTURE-001..005` | Two-hand support | P2 | Planned | **NOT_STARTED** | `Settings.max_hands` is passed to `HandDetector`, but `app.py` line 87 only reads `last_hands[0]`. |
| `FR-17` | `CAL-001..003` | Gesture calibration wizard | P2 | Planned | **NOT_STARTED** | No calibration code. |
| `FR-18` | `REC-001..003` | Custom gesture recording from landmarks | P2 | Planned | **NOT_STARTED** | No recording/matching code. |
| `FR-19` | `MOUSE-001..004` | Mouse-control profile | P2 | Planned | **NOT_STARTED** | No mouse backend or cursor/pinch code. |

---

## 3. Completed, Partial, and Missing Features

### 3.1 Completed / Implemented Features
- **Pure gesture & debounce engine (`gesturedrive/gestures.py`):** `Gesture` `str` Enum, exact 5-finger tuple mapping in `_EXACT`, 4+ finger tolerance for `OPEN_PALM`, and asymmetric `Stabilizer` (`required=3`, `none_required=5`).
- **Validated JSON config & profiles (`gesturedrive/config.py`):** `Settings` dataclass with 12 fields matching `config/default.json`; `Profile` and frozen `Binding` dataclasses; `hill_climb_racing.json` and `slideshow.json` profiles.
- **Swappable keyboard controller (`gesturedrive/controller.py`):** `KeyBackend` `Protocol`, lazy `PyAutoGUIBackend`, `DryRunBackend`, and `KeyController` supporting `hold` and `tap` modes plus `release_all()`.
- **Camera & runtime loop (`gesturedrive/camera.py`, `gesturedrive/app.py`, `gesturedrive/__main__.py`, `run.py`):** Background `ThreadedCamera`, `HandDetector`, `draw_hud()`, CLI `argparse`, and `try ... finally: controller.release_all()`.

### 3.2 Partially Completed Features
- **PyInstaller Distribution (`FR-13`):** Entry point `run.py` and frozen asset path resolution (`ROOT = Path(getattr(sys, "_MEIPASS", ...))`) are ready, and `pyinstaller>=6.0` is in `requirements-dev.txt`, but there is no `GestureDrive.spec`, no automated build/smoke-test script, and no verified `.exe` build.

### 3.3 Missing Features
- **Settings GUI (`FR-14`):** Window, profile picker, settings sliders/switches, key remapping, engine lifecycle buttons, error handling, tests.
- **System Tray & Global Hotkey (`FR-15`):** Tray icon/menu and OS-wide toggle shortcut.
- **Two-Hand Support (`FR-16`):** `HandRole`, per-hand `Stabilizer`, `"hand"` binding field in profile JSON, per-hand `KeyController` state, dual-hand HUD.
- **Gesture Calibration (`FR-17`):** Landmark feature extraction, personalized threshold classifier, GUI wizard.
- **Custom Gesture Recording (`FR-18`):** Landmark sequence capture/normalization, DTW/Euclidean matcher, GUI recorder.
- **Mouse Control (`FR-19`):** `MouseBackend` protocol, EMA cursor mapping, pinch click/drag/right-click, mouse profile.

---

## 4. Existing Bugs and Technical Weaknesses

| ID | Severity | Location | Finding |
|---|---|---|---|
| **W-1** | Medium | `gesturedrive/app.py` L102–111 | `--no-preview` disables the `cv2.waitKey(1)` branch, so `p` (pause) and `q` (quit) do not function in headless mode; only `Ctrl+C` exits. |
| **W-2** | Medium | `gesturedrive/config.py` L35–55, L70–86 | `Settings.validate()` does not validate `frame_width > 0`, `frame_height > 0`, `camera_index >= 0`, or JSON root/field types (non-dict JSON or wrong types raise `TypeError`/`AttributeError` instead of `ConfigError`). `Profile.load()` checks `spec.get("key")` is truthy, but does **not** reject invalid PyAutoGUI key names (violating PRD NFR-9). |
| **W-3** | Medium | `gesturedrive/controller.py` L60, L75–79 | `KeyController._last_tap` is a single global timestamp instead of per-binding/per-gesture; switching quickly between two different `tap` gestures suppresses the second tap within `tap_cooldown_ms`. |
| **W-4** | Medium | `gesturedrive/app.py` L81–88 | When `process_every > 1`, skipped frames do not update `last_hands`, yet `stabilizer.update(raw)` still runs every camera frame, accelerating debounce counts using stale detections. |
| **W-5** | Medium | `gesturedrive/controller.py` L26 | `pyautogui.FAILSAFE = False` disables PyAutoGUI's corner emergency stop without providing an alternative OS-level failsafe. |
| **W-6** | Low | `gesturedrive/camera.py` L54–57 | `ThreadedCamera.stop()` joins for 1.0 s and immediately calls `_cap.release()`; if a camera driver stalls inside `_cap.read()`, `release()` may race with `read()`. |
| **W-7** | Medium | `tests/` | Zero automated tests for `app.py` (`parse_args`, `draw_hud`, `run`, `main`), `camera.py` (`ThreadedCamera`), or `DryRunBackend`. |
| **W-8** | Low | `gesturedrive/app.py` L47–118 | `run()` couples CLI `argparse` directly to the blocking `while True:` loop, making GUI/tray reuse impossible without refactoring into a controllable session function. |
| **W-9** | Low | `tests/`, `requirements-dev.txt` | Missing `tests/__init__.py` and `tests/conftest.py`; `pytest-cov` is not listed in `requirements-dev.txt`; no CI workflow exists. |
| **W-10** | Low | Workspace layout | Duplicate root copies of `README.md`, `PRD.md`, `ARCHITECTURE.md`, `DEVELOPMENT_GUIDE.md` exist outside `GestureDrive/` from archive extraction. |

---

## 5. Missing Tests

| Area | What Is Missing | Target Task |
|---|---|---|
| `gesturedrive/app.py` | `parse_args()` flag overrides, `--list-profiles`, `ConfigError` exit code 2, `draw_hud()`, `run_session()` lifecycle with mocked camera/detector | `CORE-001`, `CORE-003` |
| `gesturedrive/camera.py` | `ThreadedCamera` newest-frame overwrite, `read()` timeout, `alive` on read failure, `stop()` cleanup with mocked `cv2.VideoCapture` | `CORE-001` |
| `gesturedrive/controller.py` | `DryRunBackend` log output assertions; per-binding tap cooldown | `CORE-001`, `CORE-003` |
| `gesturedrive/config.py` | Key-name validation against valid key set; `frame_width`/`frame_height`/`camera_index` bounds; malformed JSON root types | `CORE-002` |
| Future modules | `test_gui.py`, `test_tray.py`, `test_two_hand.py`, `test_calibration.py`, `test_recorder.py`, `test_mouse.py`, `test_integration.py` | Phases 2–8 |

---

## 6. Architecture Assessment & Necessary Improvements

### Strengths to Preserve
1. **Strict OpenCV isolation in logic modules:** `gestures.py`, `config.py`, and `controller.py` have zero OpenCV/MediaPipe imports (`pyautogui` is imported lazily inside `PyAutoGUIBackend.__init__`).
2. **Protocol-based dependency injection:** `KeyBackend(Protocol)` cleanly separates `KeyController` from `PyAutoGUIBackend` and `DryRunBackend`.
3. **Newest-frame-only capture:** `ThreadedCamera` avoids frame-queue latency buildup.
4. **Data-only JSON config & profiles:** Strict unknown-setting rejection and frozen `Binding` objects.

### Necessary (Minimal) Architecture Improvements
1. **Extract `run_session()` from `app.py` (`CORE-003`):** Allow CLI, GUI (`GUI-006`), and Tray (`TRAY-001`) to start/stop/pause the same recognition loop via `threading.Event` and a status callback without duplicating loop code.
2. **Pure-Python valid-key registry in `config.py` (`CORE-002`):** Validate profile keys without importing `pyautogui` (preserving headless test speed and NFR-6).
3. **Sibling `MouseBackend` protocol & `HandRole` extension (`MOUSE-001`, `GESTURE-001`):** Extend existing abstractions rather than introducing heavy frameworks.

---

## 7. Technical Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **MediaPipe / cvzone API or wheel breakage** (`mediapipe==0.10.14` pinned, Python 3.9–3.11) | Medium | High | Keep exact version pin, isolate `HandDetector` in `app.py`, smoke-test `.exe` early (`PKG-002`). |
| **PyInstaller fails to bundle MediaPipe `.tflite` / `.binarypb` assets** | High | High | Explicitly use `collect_data_files("mediapipe")` in `GestureDrive.spec` and verify `--list-profiles` + `--dry-run` in `scripts/build.py`. |
| **GUI/OpenCV thread contention on Windows** | Medium | High | Keep `CustomTkinter` mainloop on main thread; run recognition in background worker thread; keep `cv2.imshow` optional (`show_preview=False` or frame queue). |
| **Global hotkey / PyAutoGUI blocked by UAC or anti-cheat** | Medium | Medium | Document administrator elevation notes; catch `pynput` registration errors gracefully (`TRAY-002`). |
| **Single-hand regressions during two-hand & custom-gesture changes** | Medium | High | Keep `"hand"` optional (defaults to any hand), preserve `classify()` signature, run full regression suite after every task. |
| **Thumb flicker & false custom-gesture triggers** | Medium | Medium | Preserve asymmetric `Stabilizer`, prioritize built-in gestures over DTW custom matching, add `CAL-001..003`. |
