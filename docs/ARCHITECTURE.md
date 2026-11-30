# Architecture

## 1. Existing Data Flow

```text
Webcam ──► ThreadedCamera ──► mirror/flip ──► HandDetector (cvzone + MediaPipe)
                                                     │ finger states [0/1 x5]
                                                     ▼
                                             classify()  ──► raw Gesture
                                                     │
                                                     ▼
                                             Stabilizer  ──► stable Gesture
                                                     │
                                                     ▼
                 Profile (JSON) ──► KeyController ──► KeyBackend ──► OS keyboard
                                                     │
                                                     ▼
                                             HUD + preview window
```

## 2. Module Responsibilities

### Existing Modules (`gesturedrive/`)

| File | Responsibility | Imports OpenCV/MediaPipe? |
|---|---|---|
| `gestures.py` | `Gesture` enum, `classify()`, `Stabilizer` | No |
| `config.py` | `Settings`, `Profile`, `Binding`, validation, `_MEIPASS` path resolution | No |
| `controller.py` | `KeyBackend` protocol, `PyAutoGUIBackend`, `DryRunBackend`, `KeyController` | No (`pyautogui` lazy) |
| `camera.py` | `ThreadedCamera`: daemon capture thread, newest-frame-only | Yes (`cv2`, `numpy`) |
| `app.py` | CLI (`parse_args`, `main`), `HandDetector`, main loop (`run`), `draw_hud` | Yes (`cv2`, `cvzone`) |

**Core architectural rule:** Anything testable without a camera must live in a module that does not import OpenCV or MediaPipe. This keeps the unit test suite fast and hardware-free.

### Proposed Module Additions (Phases 2–7)

| File | Responsibility | Imports OpenCV/MediaPipe? |
|---|---|---|
| `gui.py` | `GestureDriveGUI` (CustomTkinter): profile picker, settings sliders, key remapper, engine controls | No |
| `tray.py` | `TrayManager` (`pystray` + `Pillow`) & configurable global hotkey (`pynput`) | No |
| `calibration.py` | `CalibrationWizard` landmark feature stats & `CalibratedClassifier` | No (pure NumPy/math) |
| `recorder.py` | `GestureRecorder` landmark sequence normalization & `CustomGestureMatcher` (DTW/Euclidean) | No (pure NumPy/math) |
| `mouse.py` | `MouseBackend` protocol, `PyAutoGUIMouseBackend`, `DryRunMouseBackend`, `MouseController` (EMA + pinch) | No (`pyautogui` lazy) |

## 3. Proposed Architectural Changes

1. **Extract `run_session()` in `app.py` (`CORE-003`):**
   - Separate the recognition loop from `argparse` CLI setup so `app.py` CLI, `gui.py`, and `tray.py` share one loop controlled by `stop_event`, `pause_event`, and an optional `on_status` callback.
2. **Pure-Python Key Allowlist & Strict Type Validation (`CORE-002`):**
   - Validate `Profile` key names in `config.py` against a static valid-key set matching PyAutoGUI without importing `pyautogui` (preserving headless import speed).
   - Validate JSON root types and positive resolution/non-negative camera indices as `ConfigError`.
3. **Per-Binding Tap Cooldown & `process_every` Sync (`CORE-003`):**
   - Track `_last_tap` per binding key/gesture in `KeyController` so switching between different tap gestures works immediately.
   - Advance `Stabilizer` only when `HandDetector` actually runs (`frame_i % process_every == 0`).
4. **Two-Hand Extension (`GESTURE-001..004`):**
   - Introduce `HandRole` (`LEFT`, `RIGHT`) and `HandState` in `gestures.py`, optional `hand` filter on `Binding`, and per-hand `_active`/`_held` dicts in `KeyController`.
5. **Mouse Control Sibling Backend (`MOUSE-001..004`):**
   - Add `MouseBackend` alongside `KeyBackend`, selected when `Profile.mode == "mouse"`.

## 4. Threading Model

### Existing Model (CLI)
- **Capture thread (daemon):** `ThreadedCamera._loop()` continuously calls `cap.read()`, stores only the latest frame under `self._lock`, and sets `self._new` (`threading.Event`).
- **Main thread:** Calls `cam.read(timeout=1.0)`, runs `HandDetector`, `classify()`, `Stabilizer`, `KeyController`, `draw_hud()`, and `cv2.imshow()` / `cv2.waitKey(1)` (OpenCV HighGUI must remain on the thread driving it).

### Extended Model (GUI & Tray)
- **Main thread (UI):** Runs `CustomTkinter` mainloop (or `pystray` loop in `--tray` mode).
- **Engine worker thread (daemon):** Runs `run_session()` (which spawns `ThreadedCamera`'s capture thread), posts lightweight status snapshots (`fps`, `gesture`, `paused`, `error`) to a thread-safe `queue.Queue` polled via `after()` by the GUI.
- **Hotkey thread (daemon):** `pynput.keyboard.GlobalHotKeys` toggles `pause_event` safely when triggered.
- **Shutdown safety:** `WM_DELETE_WINDOW`, Tray `Exit`, CLI `q`, and `KeyboardInterrupt` all set `stop_event`, join the engine thread, and guarantee `finally: controller.release_all()`.

## 5. Error Handling & Safety

- **Configuration errors:** Raise `ConfigError` (`ValueError` subclass). CLI catches `ConfigError`, logs concisely, and exits with code `2`. GUI displays validation errors in modal dialogs without crashing.
- **Camera errors:** Failed open (`not cam.opened`) returns exit code `1` (CLI) or triggers an error callback dialog (GUI). Mid-run disconnects (`not cam.alive`) exit the session loop cleanly and invoke `release_all()`.
- **Stuck-key prevention:** `finally` block in `run_session()` always calls `controller.release_all()` (and releases held mouse drag state in mouse mode).

## 6. Configuration Management

- **Settings (`config/default.json`):** Loaded into `Settings` dataclass; unknown keys rejected. Future fields (`global_hotkey`, `mouse_sensitivity`, `mouse_smoothing`, `pinch_threshold`, `drag_threshold_ms`) use safe defaults so older configs remain compatible.
- **Profiles (`profiles/*.json`):** Data-only JSON validated into `Profile` and frozen `Binding` instances. Optional `"hand"` (`"left"` / `"right"` / `None`) and `"mode"` (`"keyboard"` / `"mouse"`) preserve full backward compatibility with M1 profiles.
- **Packaging paths:** `ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))` resolves bundled `config/` and `profiles/` both in source checkouts and PyInstaller `--onefile` executables.

## 7. Extension Points

| To add... | Touch |
|---|---|
| A new game or app | `profiles/<name>.json` only |
| A new built-in gesture | `Gesture` enum and `_EXACT` table in `gestures.py`, plus `tests/test_gestures.py` |
| A custom user gesture | Record landmark template via `recorder.py` (`config/custom_gestures/<name>.json`) |
| A new input/output backend | Implement `KeyBackend` or `MouseBackend` protocol |
| A new setting | Field in `Settings`, `config/default.json`, `Settings.validate()`, GUI panel, docs |
| Two-hand bindings | Add `"hand": "left"` or `"right"` in profile binding JSON |
