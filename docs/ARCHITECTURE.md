# Architecture

## 1. Data Flow

```text
Webcam ──► ThreadedCamera ──► mirror/flip ──► HandDetector (cvzone + MediaPipe)
                                                     │
        ┌────────────────────────────────────────────┴────────────────────────────────────────────┐
        ▼ (Profile.mode == "keyboard")                                                            ▼ (Profile.mode == "mouse")
  Single-hand or Two-hand (maxHands=2)                                                   MouseController (CursorMapper + Pinch FSM)
  ├─ CalibratedClassifier ─► CustomGestureMatcher (DTW/Euclidean) ─► Stabilizer            │ index tip + thumb/index/middle ratios
  └─ classify_hands() ──► MultiHandStabilizer                                              ▼
        │                                                                           MouseBackend ──► OS cursor / clicks
        ▼
  Profile (JSON) ──► KeyController (per-hand refcounting + tap cooldowns) ──► KeyBackend ──► OS keyboard
        │
        └────────────────────────────────────────────┬────────────────────────────────────────────┘
                                                     ▼
                                      draw_hud() + preview window (optional)
                                      on_status() queue ──► GUI / Tray
```

## 2. Module Responsibilities

### Computer Vision & Session Loop (`gesturedrive/`)

| File | Responsibility | Imports OpenCV/MediaPipe? |
|---|---|---|
| `camera.py` | `ThreadedCamera`: daemon capture thread, newest-frame-only | Yes (`cv2`, `numpy`) |
| `app.py` | CLI (`parse_args`, `main`), `HandDetector`, `run_session()`, `draw_hud()` | Yes (`cv2`, `cvzone`) |

### Pure Logic & UI Modules (`gesturedrive/`)

| File | Responsibility | Imports OpenCV/MediaPipe? |
|---|---|---|
| `gestures.py` | `Gesture` enum, `HandRole`, `classify()`, `classify_hands()`, `Stabilizer`, `MultiHandStabilizer` | No |
| `config.py` | `Settings`, `Profile`, `Binding`, `VALID_KEYS`, validation, `_MEIPASS` path resolution | No |
| `controller.py` | `KeyBackend` protocol, `PyAutoGUIBackend`, `DryRunBackend`, `KeyController` | No (`pyautogui` lazy) |
| `calibration.py` | `extract_hand_features()`, `CalibrationSession`, `CalibrationProfile`, `CalibratedClassifier` | No (pure Python/math) |
| `recorder.py` | `normalize_landmarks()`, `resample_sequence()`, `GestureRecorder`, `CustomGestureMatcher` (DTW) | No (pure NumPy/math) |
| `mouse.py` | `MouseBackend` protocol, `PyAutoGUIMouseBackend`, `DryRunMouseBackend`, `CursorMapper`, `MouseController` | No (`pyautogui` lazy) |
| `gui.py` | `GestureDriveGUI` (CustomTkinter): profiles, settings, key remapper, engine controls, calibration & custom gesture wizards | No |
| `tray.py` | `TrayManager` (`pystray` + `Pillow`) & debounced `HotkeyListener` (`pynput`) | No |

**Core architectural rule:** Anything testable without a camera must live in a module that does not import OpenCV or MediaPipe. This keeps the unit and integration test suites fast, deterministic, and hardware-free (verified by `tests/test_integration.py`).

## 3. Architectural Design Highlights

1. **Reusable `run_session()` in `app.py`:**
   - Separates the recognition loop from `argparse` CLI setup so CLI (`app.run()`), `gui.py`, and `tray.py` share one loop controlled by `stop_event`, `pause_event`, and an optional `on_status` callback, plus injectable `camera_factory`, `detector_factory`, and `mouse_backend` for testing.
2. **Pure-Python Key Allowlist & Strict Type Validation:**
   - `config.py` validates `Binding.key` against `VALID_KEYS` (matching PyAutoGUI without importing `pyautogui`), enforces JSON root/field types, and validates all 17 `Settings` bounds (`ConfigError` on error).
3. **Per-Binding Tap Cooldown & `process_every` Sync:**
   - `KeyController` tracks `_last_tap` per `(hand, gesture, key)` so switching between different tap gestures works immediately.
   - `Stabilizer` and `MultiHandStabilizer` advance only on processed frames (`frame_i % process_every == 0`).
4. **Two-Hand Extension:**
   - `HandRole` (`LEFT`, `RIGHT`) and `HandState` in `gestures.py`, optional `hand` filter (`"left"`, `"right"`, `"any"`) on `Binding`, and shared-key reference counting (`_held_refcounts`) in `KeyController`.
5. **Calibration & Custom Gesture Priority:**
   - `CalibratedClassifier.classify_hand()` uses per-user z-score centroids when calibrated and falls back seamlessly to `classify()`.
   - `CustomGestureMatcher` (DTW for dynamic, Euclidean for static) is evaluated only when built-in classification returns `Gesture.NONE`.
6. **Mouse Control Sibling Backend:**
   - `MouseBackend` runs alongside `KeyBackend`, selected when `Profile.mode == "mouse"`, with EMA cursor smoothing, dead-zone filtering, and palm-normalized pinch state machine (`IDLE` / `PINCH_PENDING` / `DRAGGING`).

## 4. Threading Model

### CLI Mode
- **Capture thread (daemon):** `ThreadedCamera._loop()` continuously calls `cap.read()`, stores only the latest frame under `self._lock`, and sets `self._new` (`threading.Event`).
- **Main thread:** Calls `cam.read(timeout=1.0)`, runs `HandDetector`, classification/mouse tracking, `draw_hud()`, and `cv2.imshow()` / `cv2.waitKey(1)` (OpenCV HighGUI remains on the driving thread).

### GUI & Tray Modes
- **Main thread (UI):** Runs `CustomTkinter` mainloop (`--gui`) or `pystray` loop (`--tray`).
- **Engine worker thread (daemon):** Runs `run_session()` (which spawns `ThreadedCamera`'s capture thread), posting lightweight status snapshots (`fps`, `latency_ms`, `gesture`, `paused`) to a thread-safe `queue.Queue` polled via `after()` by the GUI.
- **Hotkey thread (daemon):** `HotkeyListener` (`pynput.keyboard.GlobalHotKeys`) debounces presses and toggles `pause_event` safely.
- **Shutdown safety:** `WM_DELETE_WINDOW`, Tray `Exit`, CLI `q`, `KeyboardInterrupt`, and permanent camera disconnect all set `stop_event`, join the worker thread, and guarantee `finally: controller.release_all()` and `mouse_ctrl.release_all()`.

## 5. Error Handling & Safety

- **Configuration errors:** Raise `ConfigError` (`ValueError` subclass). CLI catches `ConfigError`, logs concisely, and exits with code `2`. GUI displays validation errors cleanly without crashing.
- **Camera errors:** Failed open (`not cam.opened`) returns exit code `1` (CLI) or triggers a status error prompt (GUI). Mid-run timeouts (`None` while `cam.alive`) continue; permanent disconnects (`not cam.alive`) exit cleanly and release all held keys/drag state.
- **Stuck-input prevention:** `finally` block and pause transitions in `run_session()` always invoke `controller.release_all()` and `mouse_ctrl.release_all()`.

## 6. Configuration Management

- **Settings (`config/default.json`):** Loaded into `Settings` dataclass (17 validated fields including `global_hotkey`, `mouse_smoothing`, `mouse_sensitivity`, `pinch_threshold`, and `drag_threshold_ms`); unknown keys rejected.
- **Profiles (`profiles/*.json`):** Data-only JSON validated into `Profile` and frozen `Binding` instances. Optional `"hand"` (`"left"` / `"right"` / `"any"`) and `"mode"` (`"keyboard"` / `"mouse"`) preserve backward compatibility.
- **Packaging paths:** `ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))` resolves bundled `config/` and `profiles/` both in source checkouts and PyInstaller `--onefile` executables.

## 7. Extension Points

| To add... | Touch |
|---|---|
| A new game or app | `profiles/<name>.json` only |
| A new built-in gesture | `Gesture` enum and `_EXACT` table in `gestures.py`, plus `tests/test_gestures.py` |
| A custom user gesture | Record landmark template via GUI or `recorder.py` (`config/custom_gestures/<name>.json`) |
| A new input/output backend | Implement `KeyBackend` or `MouseBackend` protocol |
| A new setting | Field in `Settings`, `config/default.json`, `Settings.validate()`, GUI panel, docs |
| Two-hand bindings | Add `"hand": "left"` or `"right"` in profile binding JSON |
