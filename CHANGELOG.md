# Changelog

All notable changes to GestureDrive are documented in this file.

## [2.0.0] - 2026-12-19

### Added
- **Settings & Control GUI (`--gui`)**: CustomTkinter desktop control panel (`gesturedrive/gui.py`) with profile selector, bindings viewer and live key-capture remapper, settings sliders/switches, and background Start/Stop/Pause engine controls.
- **System Tray & Global Hotkey (`--tray`)**: `TrayManager` (`gesturedrive/tray.py`) using `pystray` and `Pillow` status badges plus debounced `pynput` OS-wide pause/resume shortcut (`global_hotkey`, default `"<ctrl>+<shift>+g"`).
- **Two-Hand Gesture Support**: `HandRole` (`LEFT`/`RIGHT`), `MultiHandStabilizer`, per-hand profile binding filters (`"hand": "left" | "right" | "any"`), shared-key reference counting in `KeyController`, dual-hand HUD status, and `profiles/racing_two_hand.json`.
- **Per-User Gesture Calibration (`--calibration`)**: Normalized hand-geometry feature extraction, `CalibrationSession`, `CalibrationProfile` persistence (`config/calibration.json`), `CalibratedClassifier` with fallback to `classify()`, and GUI Calibration Wizard.
- **Custom Gesture Recording & Matching**: `GestureRecorder` and `CustomGestureMatcher` (`gesturedrive/recorder.py`) using translation/scale-normalized landmarks, sequence resampling, DTW/Euclidean matching, `config/custom_gestures/` storage, and GUI Custom Gestures manager.
- **Mouse Control Mode**: `MouseBackend` (`DryRunMouseBackend`, `PyAutoGUIMouseBackend`), `CursorMapper` (active box, dead zone, sensitivity, EMA smoothing), palm-normalized pinch state machine (left click, sustained drag, right click), `profiles/mouse_control.json`, and `mouse_*` settings.
- **End-to-End Integration Suite**: `tests/test_integration.py` verifying cross-module flows, recovery paths, and zero OpenCV/MediaPipe imports in pure-logic and UI modules.

### Changed
- Synchronized `README.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, and `docs/DEVELOPMENT_GUIDE.md` with v2.0.0 architecture and features.
- Updated `GestureDrive.spec` to bundle `customtkinter` assets and `pystray`/`pynput`/`Pillow` dependencies alongside `mediapipe`.

## [1.0.0] - 2026-11-30

### Added
- **Core Pipeline**: Threaded webcam capture (`ThreadedCamera`), MediaPipe/cvzone 5-gesture classification (`OPEN_PALM`, `FIST`, `POINT`, `PEACE`, `THUMBS_UP`), two-level `Stabilizer`, hold/tap `KeyController` with per-binding tap cooldowns, and `DryRunBackend`/`PyAutoGUIBackend`.
- **Profiles & Config Hardening**: Validated JSON `Settings` and `Profile` schemas (`hill_climb_racing`, `slideshow`), pure-Python PyAutoGUI key allowlist (`VALID_KEYS`), and reusable `run_session()` loop.
- **Windows Packaging**: `GestureDrive.spec` and `scripts/build.py` producing single-file `dist/GestureDrive.exe` with automated CLI smoke tests.
- **Core Test Suite**: Hardware-free unit tests for CLI, HUD, camera, config, controller, and gestures.
