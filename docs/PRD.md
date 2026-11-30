# GestureDrive — Product Requirements Document (PRD)

| | |
|---|---|
| **Version** | 2.0 (Finalized for Ralph Loop Execution) |
| **Status** | Ready for Human Approval |
| **Owner** | Project Author |
| **Last Updated** | 2026-11-30 |

---

## A. Project Overview

### 1. Problem Statement
- Desktop games, presentation tools, and media apps rely on physical keyboard and mouse input, limiting touch-free interaction (presenting from across a room, cooking, exercising, accessibility needs) and physical gameplay.
- Existing gesture utilities are often heavyweight, closed-source, tied to proprietary depth cameras, or lack configurable per-application profiles.
- Early single-script prototypes hard-code keys, lack automated tests, omit stuck-key safety guarantees, and require source edits to switch games.

### 2. Project Vision
A lightweight, open-source, CPU-only, profile-driven gesture-to-input desktop layer that turns standard webcam hand gestures into safe, low-latency keyboard and mouse actions with both CLI and graphical usability.

### 3. Target Users
| Persona | Need |
|---|---|
| **Casual Gamer** | Play keyboard-driven games (e.g., *Hill Climb Racing*) hands-free with reliable hold/tap controls. |
| **Presenter / Teacher** | Advance/rewind slides and toggle black screen from a distance without a clicker. |
| **Student / Developer** | Study modular computer vision and real-time control architecture with hardware-free unit tests. |
| **Accessibility User** | Trigger keyboard or cursor actions without sustained physical keypresses. |

### 4. Main Objectives
- **G1 — Real-Time CPU-Only Recognition:** Sustain ≥ 20 FPS at 640×480 on a mid-range laptop CPU with no GPU.
- **G2 — Profile-Driven Configurability:** Add or switch games/apps via validated JSON files in `profiles/` without code changes.
- **G3 — Safety First:** Never leave keys stuck down across hand loss, pause, quit, `Ctrl+C`, or unhandled exceptions.
- **G4 — Maintainable & Testable:** Keep OpenCV/MediaPipe out of pure logic modules (`gestures.py`, `config.py`, `controller.py`) with high automated test coverage.
- **G5 — Easy Distribution & Usability:** Provide a single-file Windows `.exe`, Settings GUI, and unobtrusive system-tray mode.

### 5. User Stories
- **U1:** As a gamer, I can hold an open palm to accelerate, make a fist to brake, and show thumbs-up to pause.
- **U2:** As a presenter, I can show a peace sign for next slide, point for previous slide, and fist for black screen.
- **U3:** As any user, I can pause all gesture input instantly (preview `p` key or global hotkey) and release held keys safely.
- **U4:** As any user, I can switch games/apps via `--profile` or a GUI dropdown without editing code.
- **U5:** As a power user, I can remap keys in the GUI, calibrate gestures to my hand, or record custom gestures.
- **U6:** As a non-developer on Windows, I can run a standalone `GestureDrive.exe` without installing Python.
- **U7:** As a hands-free desktop user, I can use a mouse-control profile to move the cursor with my index finger and click by pinching.

---

## B. Scope

### 1. Primary Features (P0 — Core MVP)
- `FR-001` through `FR-009`: Threaded webcam capture, MediaPipe/cvzone single-hand detection, 5-gesture classification, N-frame debouncing, hold/tap bindings, safety key release, JSON profiles, validated `config/default.json` settings, pause/quit controls.

### 2. Secondary Features (P1 — CLI Diagnostics, Hardening & Packaging)
- `FR-010` through `FR-012`: HUD overlay, `--dry-run` mode, CLI flags (`--list-profiles`, `--camera`, `--no-preview`, `--verbose`, `--version`).
- `CORE-001` through `CORE-003`: Automated verification tests for `app.py`/`camera.py`, strict schema/key-name validation, testable `run_session()` refactor + per-binding tap cooldown fix.
- `FR-013` (`PKG-001`..`PKG-003`): Reproducible PyInstaller single-file Windows `.exe` packaging and smoke-test verification.

### 3. Future / Phase 2+ Features (P2)
- `GUI-001`..`GUI-008`: CustomTkinter Settings & Control GUI.
- `TRAY-001`..`TRAY-003`: System-tray mode (`pystray`) and configurable global hotkey (`pynput`).
- `GESTURE-001`..`GESTURE-005`: Two-hand support (`HandRole.LEFT` / `HandRole.RIGHT`) with per-hand profile bindings.
- `CAL-001`..`CAL-003`: Per-user gesture calibration wizard using hand landmark geometry.
- `REC-001`..`REC-003`: Custom gesture recording and DTW/Euclidean landmark matching.
- `MOUSE-001`..`MOUSE-004`: Mouse-control profile (index-tip cursor movement with EMA smoothing + pinch click/drag/right-click).

### 4. Non-Goals (Out of Scope)
- Mobile apps (iOS/Android) or native game-engine SDK plugins.
- Training or fine-tuning deep neural networks (MediaPipe pre-trained landmarks + statistical/DTW matching only).
- Multi-user or networked/cloud gesture streaming.
- Voice commands or full virtual keyboard text typing.

---

## C. Functional Requirements

> **Status Legend:** `DONE` = implemented & verified; `NEEDS_REVIEW` = implemented, needs automated/hardware verification; `PARTIAL` = partially implemented; `NOT_STARTED` = planned.

### C.1 Core & CLI Requirements (`FR-001` – `FR-012`)

#### `FR-001` — Threaded Webcam Capture
- **Priority:** P0 | **Status:** `NEEDS_REVIEW` | **Dependencies:** OpenCV (`cv2.VideoCapture`)
- **Description:** Capture frames on a background daemon thread (`ThreadedCamera`), keeping only the newest frame and signaling consumers via `threading.Event`.
- **Acceptance Criteria:** (1) Background thread reads frames continuously; (2) Stale frames overwritten so `read(timeout)` returns newest frame; (3) `opened` and `alive` accurately reflect camera state; (4) `stop()` joins thread and releases capture cleanly.
- **Testing Requirements:** Unit test `ThreadedCamera` lifecycle, newest-frame replacement, timeout, and failure handling with mocked `cv2.VideoCapture` (`CORE-001`).
- **Security Considerations:** Camera frames remain strictly in memory; never written to disk or network.
- **Edge Cases:** Camera index busy/missing (`opened == False`), camera unplugged mid-session (`alive == False`), blocked driver on `stop()`.

#### `FR-002` — Hand & Finger-State Detection
- **Priority:** P0 | **Status:** `NEEDS_REVIEW` | **Dependencies:** `FR-001`, `cvzone`, `mediapipe==0.10.14`
- **Description:** Detect hand landmarks and 5-element binary finger states `[thumb, index, middle, ring, pinky]` via `cvzone.HandTrackingModule.HandDetector` using configured `detection_confidence` and `flip_handedness`.
- **Acceptance Criteria:** (1) Mirrors frame before detection when `mirror=True`; (2) Skips detection on non-matching `process_every` frames without corrupting state; (3) Extracts `fingersUp()` list safely.
- **Testing Requirements:** Mock `HandDetector` in `app.py` session tests (`CORE-001`, `CORE-003`).
- **Security Considerations:** Local on-device MediaPipe inference only.
- **Edge Cases:** No hand in frame, partial hand at border, inverted thumb when `flip_handedness` mismatches webcam mirroring.

#### `FR-003` — Core Gesture Classification
- **Priority:** P0 | **Status:** `DONE` | **Dependencies:** `FR-002`
- **Description:** Pure function `classify(fingers)` in `gesturedrive/gestures.py` maps 5 finger states to `Gesture` enum: `OPEN_PALM` (4+ fingers up), `FIST` `(0,0,0,0,0)`, `POINT` `(0,1,0,0,0)`, `PEACE` `(0,1,1,0,0)`, `THUMBS_UP` `(1,0,0,0,0)`, else `Gesture.NONE`.
- **Acceptance Criteria:** (1) Valid 5-element sequence maps deterministically; (2) Invalid length returns `Gesture.NONE`; (3) Zero OpenCV imports in `gestures.py`.
- **Testing Requirements:** Parametrized unit tests in `tests/test_gestures.py` (8 existing cases + full 32-pattern coverage recommended).
- **Security Considerations:** Pure deterministic function; no side effects.
- **Edge Cases:** Non-5-length sequence, truthy/int values, 4-finger `OPEN_PALM` tolerance.

#### `FR-004` — Two-Level Gesture Debounce
- **Priority:** P0 | **Status:** `DONE` | **Dependencies:** `FR-003`
- **Description:** `Stabilizer(required=3, none_required=5)` requires `required` consecutive identical frames to switch to a gesture and `none_required` consecutive `NONE` frames to release to `NONE`.
- **Acceptance Criteria:** (1) Flickering frames do not alter `stable`; (2) `ValueError` raised if `required < 1` or `none_required < 1`; (3) `reset()` clears state immediately.
- **Testing Requirements:** Existing 4 unit tests in `tests/test_gestures.py`.
- **Security Considerations:** Bounded integer counts prevent infinite lockup.
- **Edge Cases:** Alternating flicker (`FIST`/`OPEN_PALM`), hand leaving frame mid-transition, `process_every > 1` frame-skip interaction (`CORE-003`).

#### `FR-005` — Hold and Tap Key Bindings
- **Priority:** P0 | **Status:** `DONE` | **Dependencies:** `FR-003`, `FR-004`, `FR-007`
- **Description:** `KeyController` dispatches `hold` (`key_down` on enter, `key_up` on leave) and `tap` (`key_down` + `key_up` once per gesture entry respecting `tap_cooldown_ms`) via `KeyBackend` protocol.
- **Acceptance Criteria:** (1) Acts only when stable gesture changes; (2) Switches held keys cleanly (`key_up` old before `key_down` new); (3) Unbound gestures do nothing; (4) Tap cooldown enforced per binding (`CORE-003`).
- **Testing Requirements:** Existing 5 tests in `tests/test_controller.py` + per-binding cooldown test (`CORE-003`).
- **Security Considerations:** Only dispatches validated binding keys through `KeyBackend`.
- **Edge Cases:** Rapid transition between two different `tap` bindings, `tap_cooldown_ms == 0`, clock monotonicity.

#### `FR-006` — Safety Key Release
- **Priority:** P0 | **Status:** `DONE` | **Dependencies:** `FR-005`
- **Description:** Release all held keys when hand disappears (`Stabilizer` → `NONE`), when paused, and on exit (`try ... finally: controller.release_all()`).
- **Acceptance Criteria:** (1) `release_all()` calls `key_up` on held key and resets `active = Gesture.NONE`; (2) Runs on `q`, `KeyboardInterrupt`, camera disconnect, and unexpected exceptions.
- **Testing Requirements:** `test_release_all_frees_held_key` + session-exit failure tests in `CORE-001`/`CORE-003`.
- **Security Considerations:** Prevents unintended continuous OS input.
- **Edge Cases:** Camera unplug while holding gas (`OPEN_PALM`), exception inside `PyAutoGUIBackend`.

#### `FR-007` — JSON Game Profiles
- **Priority:** P0 | **Status:** `DONE` | **Dependencies:** None
- **Description:** Load `profiles/<name>.json` or explicit `.json` paths via `Profile.load()` and `resolve_profile_path()`; enumerate via `list_profiles()`. Ship `hill_climb_racing.json` and `slideshow.json`.
- **Acceptance Criteria:** (1) Requires `name` and `bindings`; (2) Rejects unknown gestures, `"NONE"`, invalid modes, missing keys, and invalid key names (`CORE-002`) with `ConfigError`; (3) CLI exits with code `2` on `ConfigError`.
- **Testing Requirements:** Existing tests in `tests/test_config.py` + invalid key-name & malformed JSON root tests (`CORE-002`).
- **Security Considerations:** Data-only JSON parsing (`json.loads`); rejects unknown gestures/modes/keys; no code execution.
- **Edge Cases:** Empty `bindings`, non-dict JSON root, nonexistent profile name, `sys._MEIPASS` frozen path.

#### `FR-008` — Validated Application Settings
- **Priority:** P0 | **Status:** `DONE` | **Dependencies:** None
- **Description:** Load 12 settings from `config/default.json` (or `--config` path) into `Settings` dataclass; fall back to defaults if default path absent; reject unknown settings and invalid ranges with `ConfigError`.
- **Acceptance Criteria:** (1) Unknown keys raise `ConfigError`; (2) `detection_confidence` in `(0, 1]`; (3) Frame counts and `max_hands` `>= 1`; (4) `tap_cooldown_ms >= 0`; (5) Resolution/camera/type validation (`CORE-002`).
- **Testing Requirements:** Existing `tests/test_config.py` + `CORE-002` type/bounds tests.
- **Security Considerations:** Rejects unknown config keys; safe JSON parsing only.
- **Edge Cases:** Missing config file (uses defaults), wrong JSON types (string where int expected), invalid JSON syntax.

#### `FR-009` — Pause, Resume, and Quit Controls
- **Priority:** P0 | **Status:** `NEEDS_REVIEW` | **Dependencies:** `FR-006`, `FR-010`
- **Description:** In preview window, `p` toggles pause (resets `Stabilizer`, calls `release_all()`), `q` quits cleanly; `Ctrl+C` exits cleanly everywhere.
- **Acceptance Criteria:** (1) `p` pauses and releases held keys immediately; (2) `p` again resumes; (3) `q` and `Ctrl+C` exit with code 0 and zero held keys.
- **Testing Requirements:** Mocked `cv2.waitKey` test in `CORE-001` / `CORE-003`.
- **Security Considerations:** Immediate local pause prevents unintended inputs when user turns away.
- **Edge Cases:** `--no-preview` mode disables `cv2.waitKey` (mitigated later by tray/global hotkey in `TRAY-002`).

#### `FR-010` — HUD Overlay
- **Priority:** P1 | **Status:** `NEEDS_REVIEW` | **Dependencies:** `FR-001`, `FR-003`, `FR-009`
- **Description:** `draw_hud()` overlays profile name, `PAUSED` or active `Gesture.name`, rolling FPS, per-frame latency (ms), `DRY RUN` badge, and `q quit | p pause` hint.
- **Acceptance Criteria:** (1) HUD renders cleanly on 640×480 frame without obscuring hand landmarks; (2) Hidden when `--no-preview` or `show_preview=False`.
- **Testing Requirements:** Unit test `draw_hud()` with numpy array / mocked `cv2.putText` (`CORE-001`).
- **Security Considerations:** Displays only local state; no sensitive data.
- **Edge Cases:** Very long profile name, `fps == 0.0` initial frames, small `frame_height`.

#### `FR-011` — Dry-Run Mode
- **Priority:** P1 | **Status:** `DONE` | **Dependencies:** `FR-005`
- **Description:** `--dry-run` injects `DryRunBackend` into `KeyController`, logging `key_down` / `key_up` without OS keystrokes.
- **Acceptance Criteria:** (1) Zero `pyautogui` import or OS key events in `--dry-run`; (2) Logs clearly show key down/up events; (3) HUD shows `DRY RUN`.
- **Testing Requirements:** Unit test `DryRunBackend` log output (`CORE-001`).
- **Security Considerations:** Safe sandbox mode for testing untrusted profiles.
- **Edge Cases:** Combined with `--verbose` and `--no-preview`.

#### `FR-012` — CLI Options
- **Priority:** P1 | **Status:** `NEEDS_REVIEW` | **Dependencies:** `FR-007`, `FR-008`, `FR-011`
- **Description:** `argparse` CLI supporting `-p/--profile`, `-c/--config`, `--camera`, `--dry-run`, `--no-preview`, `--list-profiles`, `-v/--verbose`, `--version`.
- **Acceptance Criteria:** (1) `--list-profiles` prints profiles and exits 0; (2) `--camera` and `--no-preview` override settings; (3) `ConfigError` logs message and returns exit code 2.
- **Testing Requirements:** Unit tests for `parse_args()` and `main()` (`CORE-001`).
- **Security Considerations:** CLI path arguments passed to safe JSON loader only.
- **Edge Cases:** Missing `--config` file path explicitly passed by user vs default path.

---

### C.2 Core Hardening & Packaging Requirements (`CORE-*`, `FR-013`)

#### `CORE-001` — Core Verification Tests (CLI, HUD, Camera, DryRun)
- **Priority:** P1 | **Status:** `NOT_STARTED` | **Dependencies:** `FR-001..012`
- **Description:** Close `NEEDS_REVIEW` gaps by adding unit tests (with mocked `cv2`) for `parse_args()`, `main()`, `draw_hud()`, `ThreadedCamera`, and `DryRunBackend`.
- **Acceptance Criteria:** `tests/test_camera.py` and `tests/test_app.py` pass without webcam/display hardware; `DryRunBackend` tested in `tests/test_controller.py`.
- **Testing Requirements:** Automated `pytest` suite passes cleanly; `tests/__init__.py` and `tests/conftest.py` created.
- **Security Considerations:** No real keystrokes or camera access during tests.
- **Edge Cases:** Mocked camera disconnect, `ConfigError` exit code 2, `--list-profiles`.

#### `CORE-002` — Config & Key-Name Validation Hardening
- **Priority:** P1 | **Status:** `NOT_STARTED` | **Dependencies:** `FR-007`, `FR-008`
- **Description:** Validate `frame_width > 0`, `frame_height > 0`, `camera_index >= 0`, JSON dict/field types (`ConfigError` on bad types), and validate profile `Binding.key` against a pure-Python valid PyAutoGUI key-name set (no `pyautogui` import).
- **Acceptance Criteria:** Invalid types, negative dimensions/camera index, and unknown key names raise `ConfigError`; `config.py` retains zero OpenCV/PyAutoGUI imports.
- **Testing Requirements:** Unit tests in `tests/test_config.py` covering every invalid case.
- **Security Considerations:** Enforces NFR-9 strict input allowlisting on profile keys.
- **Edge Cases:** Case sensitivity of key names, numeric/punctuation keys (`0`-`9`, `space`, `f1`-`f12`, `esc`), non-dict JSON root (`[]`).

#### `CORE-003` — Session Runner Refactor & Tap Cooldown Fix
- **Priority:** P1 | **Status:** `NOT_STARTED` | **Dependencies:** `CORE-001`, `CORE-002`
- **Description:** Extract reusable `run_session(settings, profile, backend, stop_event, pause_event, on_status)` from `app.run()` for CLI/GUI/Tray reuse; fix `KeyController` to track tap cooldown per binding; ensure `Stabilizer` only advances on processed frames when `process_every > 1`.
- **Acceptance Criteria:** Existing CLI behavior identical; `stop_event` stops session cleanly and releases keys; rapid switching between two tap gestures respects independent cooldowns.
- **Testing Requirements:** Unit tests for per-binding cooldown, `process_every=2` stabilizer behavior, and `run_session()` stop/pause events.
- **Security Considerations:** Guarantees `release_all()` in `finally` on all callers.
- **Edge Cases:** Concurrent `stop_event` and camera read timeout, `pause_event` toggled mid-hold.

#### `FR-013` (`PKG-001`..`PKG-003`) — Windows PyInstaller Packaging
- **Priority:** P1 | **Status:** `PARTIAL` | **Dependencies:** `CORE-001..003`
- **Description:** Provide version-controlled `GestureDrive.spec` (`--onefile`, MediaPipe data collection, `profiles/` and `config/` bundled), `scripts/build.py` automation + smoke tests, and verified documentation.
- **Acceptance Criteria:** `python scripts/build.py` builds `dist/GestureDrive.exe` and passes `--version` and `--list-profiles` smoke tests.
- **Testing Requirements:** Automated smoke tests in `scripts/build.py` plus manual `--dry-run` verification on Windows.
- **Security Considerations:** Reproducible local build; document code-signing / Windows Defender smartscreen caveats.
- **Edge Cases:** Missing `.tflite` MediaPipe assets in `_MEIPASS`, locked `dist/` executable, path separators on non-Windows.

---

### C.3 Settings GUI Requirements (`GUI-001` – `GUI-008`, `FR-14`)

| ID | Feature Name | Description | Priority | Status | Dependencies | Acceptance Criteria | Testing Requirements | Security Considerations | Edge Cases |
|---|---|---|---|---|---|---|---|---|---|
| **GUI-001** | GUI Entry Point | Create `gesturedrive/gui.py` (`GestureDriveGUI(CTk)`) with dark theme, sidebar + content layout, status bar, and `--gui` CLI flag. | P2 | `NOT_STARTED` | `FR-012` | `python -m gesturedrive --gui` opens responsive 800×600 window; CLI mode unchanged; no module-level OpenCV import. | Unit test `--gui` arg parsing and mocked `GestureDriveGUI` init. | Friendly error if `customtkinter` missing; no network calls. | Headless env without display; missing `customtkinter`. |
| **GUI-002** | Profile Dropdown | Add profile selector `CTkComboBox` in sidebar using `list_profiles()` + `Profile.load()`, showing description and bindings table. | P2 | `NOT_STARTED` | `GUI-001`, `FR-007` | Lists all profiles; defaults to `hill_climb_racing`; updates bindings panel on change; corrupt profile shows error message. | Unit tests with fixture profiles and corrupt JSON. | Uses validated `Profile.load()`. | Empty `profiles/` dir; file deleted after startup. |
| **GUI-003** | Config Load & Save | Load `Settings.load()` into GUI state; support Save to `config/default.json` and Reset to Defaults with confirmation. | P2 | `NOT_STARTED` | `GUI-001`, `CORE-002` | Loads current config; saves indented valid JSON; Reset restores `Settings()` defaults. | Unit tests for roundtrip JSON save/load/reset. | Validates via `Settings.validate()` before write. | Read-only config file; missing `config/` dir. |
| **GUI-004** | Settings Sliders & Switches | Provide sliders/entries/switches for all 12 `Settings` fields with live value labels. | P2 | `NOT_STARTED` | `GUI-003` | All 12 settings editable within valid ranges; live labels update smoothly. | Unit tests verifying widget-to-`Settings` mapping for all 12 fields. | Bounded widget ranges match `Settings.validate()`. | Non-numeric entry text; window resize/scrolling. |
| **GUI-005** | Key Remapping UI | Display all gestures with bound key & `hold`/`tap` toggle; click-to-capture key dialog; Save/Revert profile JSON. | P2 | `NOT_STARTED` | `GUI-002`, `CORE-002` | Captures tkinter `<Key>` event, maps to PyAutoGUI key name, validates, saves/reverts profile. | Unit tests for key mapping, validation, save, revert. | Rejects invalid key names; confirms overwrite. | Special keys (`F1`-`F12`, arrows, `Esc`); duplicate key warnings. |
| **GUI-006** | Engine Start/Stop/Pause | Sidebar Start/Stop/Pause buttons running `run_session()` on background daemon thread with live status bar updates and `WM_DELETE_WINDOW` cleanup. | P2 | `NOT_STARTED` | `GUI-002`, `GUI-004`, `CORE-003` | Start launches engine thread; Stop/Close releases all keys; Pause toggles safely; GUI stays responsive. | Mocked engine lifecycle tests (start, pause, stop, window close). | Guarantees `release_all()` on stop and window close. | Rapid double-click Start; camera disconnect mid-run. |
| **GUI-007** | GUI Validation & Error Dialogs | Centralize pre-start validation, file I/O error dialogs, camera troubleshooting prompts, and thread exception surfacing. | P2 | `NOT_STARTED` | `GUI-004`, `GUI-005`, `GUI-006` | Zero unhandled exceptions in UI or worker thread; clear dialogs for all failure modes. | Unit tests triggering each validation/I/O/camera error path. | No raw stack traces exposed; safe error logging. | Concurrent clicks during save; locked files. |
| **GUI-008** | GUI Integration Test Suite | Create `tests/test_gui.py` testing full GUI workflows headlessly via mocks. | P2 | `NOT_STARTED` | `GUI-007` | ≥ 90% coverage of `gui.py`; runs headlessly in `< 10 s`. | `pytest tests/test_gui.py` passes in CI without display. | Mocked backend prevents real keystrokes. | Thread cleanup in mocked tests. |

---

### C.4 System Tray & Global Hotkeys (`TRAY-001` – `TRAY-003`, `FR-15`)

| ID | Feature Name | Description | Priority | Status | Dependencies | Acceptance Criteria | Testing Requirements | Security Considerations | Edge Cases |
|---|---|---|---|---|---|---|---|---|---|
| **TRAY-001** | System Tray Icon & Menu | Create `gesturedrive/tray.py` (`TrayManager` via `pystray` + `Pillow`) with dynamic status icon (green/yellow/red), menu (Start, Stop, Pause/Resume, Profile submenu, Open GUI, Exit), and `--tray` CLI flag. | P2 | `NOT_STARTED` | `GUI-006` | `--tray` launches minimized; menu actions control engine & switch profiles; Exit releases all keys and removes icon. | Unit tests mocking `pystray` for menu structure, icon states, callbacks. | Exit always invokes `release_all()`. | Headless Linux without tray support; OS sleep/wake. |
| **TRAY-002** | Global Hotkey Toggle | Register configurable global hotkey (`global_hotkey` setting, default `"<ctrl>+<shift>+g"`) via `pynput.keyboard.GlobalHotKeys` to toggle pause/resume from any app. | P2 | `NOT_STARTED` | `TRAY-001`, `CORE-002` | Global shortcut toggles engine pause state regardless of focused window; cleaned up on exit. | Unit tests mocking `pynput` for parsing, callback, error handling, cleanup. | Catches hook failures gracefully; no keylogging stored. | Hotkey conflict with other apps; invalid hotkey string; UAC restrictions. |
| **TRAY-003** | Tray & Hotkey Test Suite | Create `tests/test_tray.py` covering menu, state transitions, hotkey parsing/cleanup. | P2 | `NOT_STARTED` | `TRAY-002` | ≥ 85% coverage of `tray.py`; runs without display or keyboard hooks. | `pytest tests/test_tray.py` passes headlessly. | No real OS hooks installed during tests. | Background thread teardown. |

---

### C.5 Two-Hand Gesture Support (`GESTURE-001` – `GESTURE-005`, `FR-16`)

| ID | Feature Name | Description | Priority | Status | Dependencies | Acceptance Criteria | Testing Requirements | Security Considerations | Edge Cases |
|---|---|---|---|---|---|---|---|---|---|
| **GESTURE-001** | `HandRole` & Dual-Hand Detection | Add `HandRole` (`LEFT`, `RIGHT`) and `HandState` in `gestures.py`; classify up to 2 hands using cvzone handedness (accounting for `mirror` / `flip_handedness`) with independent per-hand `Stabilizer`. | P2 | `NOT_STARTED` | `CORE-003` | Detects and stabilizes 0, 1, or 2 hands independently; single-hand behavior unchanged. | Unit tests in `test_gestures.py` for 0/1/2 hands, mirror flip, independent debounce. | Pure logic in `gestures.py`; no OpenCV imports. | Two hands classified as same side; hands crossing; one hand leaves frame. |
| **GESTURE-002** | Two-Hand Profile Schema | Add optional `hand: Optional[str]` (`"left"`, `"right"`, `None`) to `Binding` in `config.py`; add `profiles/racing_two_hand.json`. | P2 | `NOT_STARTED` | `GESTURE-001`, `CORE-002` | Single-hand profiles without `"hand"` load identically; invalid `"hand"` raises `ConfigError`. | Unit tests in `test_config.py` for valid/invalid `"hand"` and backward compatibility. | Schema allowlist rejects unknown `"hand"` values. | Same gesture bound to both hands with different keys; mixed bindings. |
| **GESTURE-003** | Per-Hand `KeyController` Routing | Track `_active` and `_held` per `HandRole` in `KeyController`; `apply(gesture, hand_role=None)` and `release_hand(hand_role)`. | P2 | `NOT_STARTED` | `GESTURE-001`, `GESTURE-002`, `CORE-003` | Two hands hold different keys simultaneously; releasing one hand preserves the other's held key; `release_all()` frees both. | Unit tests in `test_controller.py` for dual holds, selective release, single-hand compat. | Prevents cross-hand key collisions/leaks. | Both hands trigger same key; rapid hand swap. |
| **GESTURE-004** | Two-Hand Main Loop Integration | Auto-enable `max_hands=2` when a two-hand profile is loaded; update `run_session()` and `draw_hud()` to process and display `L:` and `R:` states. | P2 | `NOT_STARTED` | `GESTURE-003` | Two-hand profile works end-to-end; single-hand profiles stay `max_hands=1` unless configured otherwise. | Mocked pipeline test for dual-hand frames and HUD rendering. | Pause and exit call `release_all()` across all hands. | Only 1 hand visible in two-hand profile; FPS impact ≥ 15 FPS. |
| **GESTURE-005** | Two-Hand Comprehensive Tests | Add `tests/test_two_hand.py` verifying end-to-end dual-hand flows and single-hand regression parity. | P2 | `NOT_STARTED` | `GESTURE-004` | ≥ 85% coverage of two-hand code; zero single-hand regressions. | `pytest` passes all new and existing tests. | Uses fake backend only. | Hand disappearance + simultaneous tap/hold mix. |

---

### C.6 Gesture Calibration (`CAL-001` – `CAL-003`, `FR-17`)

| ID | Feature Name | Description | Priority | Status | Dependencies | Acceptance Criteria | Testing Requirements | Security Considerations | Edge Cases |
|---|---|---|---|---|---|---|---|---|---|
| **CAL-001** | Calibration Data Collection | Create `gesturedrive/calibration.py` (`CalibrationWizard`) extracting normalized landmark distance ratios/angles over N frames per gesture and saving stats to JSON (`config/calibration.json`). | P2 | `NOT_STARTED` | `GESTURE-001` | Captures samples for all 5 gestures, computes mean/std, saves and loads JSON cleanly. | Unit tests for feature extraction, normalization, stats, and JSON roundtrip. | Stores numerical landmark ratios only (no raw images). | Hand moves/lost during capture; varying hand sizes. |
| **CAL-002** | Calibrated Classifier | Add `CalibratedClassifier` using saved thresholds/centroids with seamless fallback to `classify()`, plus `--calibration` CLI flag. | P2 | `NOT_STARTED` | `CAL-001` | Uses personalized thresholds when calibrated; falls back cleanly to standard `classify()` when absent/invalid. | Unit tests for calibrated match, fallback, and corrupt calibration file handling. | Rejects malformed calibration JSON safely. | Different hand side vs calibrated hand; camera distance shift. |
| **CAL-003** | Calibration Wizard GUI & Tests | Add "Calibrate" wizard dialog in `gui.py` with step prompts & progress bar, plus `tests/test_calibration.py`. | P2 | `NOT_STARTED` | `CAL-002`, `GUI-001` | Wizard runs end-to-end in GUI and saves calibration; `test_calibration.py` covers ≥ 85% of module. | `pytest tests/test_calibration.py` passes headlessly. | No images written to disk. | User cancels mid-calibration; camera missing. |

---

### C.7 Custom Gesture Recording (`REC-001` – `REC-003`, `FR-18`)

| ID | Feature Name | Description | Priority | Status | Dependencies | Acceptance Criteria | Testing Requirements | Security Considerations | Edge Cases |
|---|---|---|---|---|---|---|---|---|---|
| **REC-001** | Landmark Sequence Recording | Create `gesturedrive/recorder.py` (`GestureRecorder`) capturing 21×3 landmarks, wrist-origin + scale normalizing, resampling to fixed frame count, and saving templates to `config/custom_gestures/<name>.json`. | P2 | `NOT_STARTED` | `GESTURE-001` | Captures static and dynamic templates, normalizes translation/scale, saves/loads valid JSON. | Unit tests for normalization, resampling, state machine, JSON roundtrip. | Strict safe filename sanitization for `<name>`. | Hand lost mid-recording; very short capture; path traversal in gesture name. |
| **REC-002** | Custom Gesture Matching (DTW) | Add pure-NumPy DTW (dynamic) and Euclidean (static) `CustomGestureMatcher` checked only when built-in `classify()` returns `NONE`; allow custom gesture names in profiles. | P2 | `NOT_STARTED` | `REC-001`, `GESTURE-002` | Built-in gestures take priority; custom templates match below threshold and bind in profiles. | Unit tests for DTW accuracy, threshold rejection, profile binding integration. | Unknown/unrecorded gesture names rejected on profile load unless template exists. | Similar templates; fast vs slow gesture speed; added latency < 20 ms. |
| **REC-003** | Custom Gesture GUI & Tests | Add Custom Gestures panel in `gui.py` (Record, Test, Delete templates) and `tests/test_recorder.py`. | P2 | `NOT_STARTED` | `REC-002`, `GUI-001` | Record/Test/Delete work in GUI; `test_recorder.py` passes with ≥ 85% coverage. | `pytest tests/test_recorder.py` passes headlessly. | Safe file deletion limited to `custom_gestures/` dir. | Duplicate name overwrite; empty template list. |

---

### C.8 Mouse Control (`MOUSE-001` – `MOUSE-004`, `FR-19`)

| ID | Feature Name | Description | Priority | Status | Dependencies | Acceptance Criteria | Testing Requirements | Security Considerations | Edge Cases |
|---|---|---|---|---|---|---|---|---|---|
| **MOUSE-001** | `MouseBackend` Protocol | Create `gesturedrive/mouse.py` with `MouseBackend` protocol (`move_to`, `click`, `right_click`, `mouse_down`, `mouse_up`, `scroll`), `PyAutoGUIMouseBackend`, and `DryRunMouseBackend`. | P2 | `NOT_STARTED` | `CORE-003` | Protocol defined; PyAutoGUI backend clamps to screen bounds; DryRun logs events without moving cursor. | Unit tests for `DryRunMouseBackend` and bounds clamping. | `--dry-run` prevents cursor movement. | Multi-monitor coordinates; screen edges. |
| **MOUSE-002** | Finger-to-Cursor Mapping | Add `MouseController` mapping index tip (landmark #8) to screen coordinates with active box padding, dead zone, sensitivity, and EMA smoothing. | P2 | `NOT_STARTED` | `MOUSE-001` | Smooth jitter-free cursor movement matching frame mirroring; configurable smoothing & sensitivity. | Unit tests for coordinate transform, EMA smoothing, dead zone, edge clamping. | Pure math; zero OpenCV imports in `mouse.py`. | Hand near frame edge; rapid movement lag. |
| **MOUSE-003** | Pinch Click & Drag Detection | Detect palm-normalized thumb-index (4–8) pinch: quick pinch = left click, sustained pinch = drag (`mouse_down`/`mouse_up`), thumb-middle (4–12) = right click, with debounce. | P2 | `NOT_STARTED` | `MOUSE-002` | Left click, drag start/end, and right click fire reliably with configurable thresholds; drag released on hand loss/pause. | Unit tests for normalized distance, pinch state machine, drag release on loss. | Must release `mouse_up` on pause/exit/hand loss (no stuck mouse button). | Hand rotation; rapid pinch-release; finger occlusion. |
| **MOUSE-004** | Mouse Profile & Integration | Add `"mode": "keyboard" | "mouse"` to `Profile`, mouse settings to `Settings`, `profiles/mouse_control.json`, app-loop wiring, and `tests/test_mouse.py`. | P2 | `NOT_STARTED` | `MOUSE-003`, `CORE-002` | `mouse_control.json` activates mouse mode; keyboard profiles unchanged; `test_mouse.py` passes ≥ 85% coverage. | Mode validated in `Profile.load()`. | Switching between mouse and keyboard profiles cleanly. |

---

## D. Non-Functional Requirements

| ID | Category | Requirement | Target |
|---|---|---|---|
| **NFR-1** | Performance | CPU-only frame processing at 640×480 on mid-range laptop CPU | ≥ 20 FPS (≥ 15 FPS in two-hand/DTW mode) |
| **NFR-2** | Latency | End-to-end capture-to-input dispatch latency | < 150 ms |
| **NFR-3** | Reliability | Zero stuck keys or stuck mouse buttons across any exit, pause, or hand-loss path | 0 stuck-input incidents |
| **NFR-4** | Accuracy | Built-in 5-gesture recognition in normal indoor lighting at 40–80 cm | ≥ 95% |
| **NFR-5** | Usability | Zero-config CLI first run (`python -m gesturedrive`), plus GUI & single-file `.exe` | 100% first-run success |
| **NFR-6** | Maintainability | Pure logic modules (`gestures.py`, `config.py`, `controller.py`, `calibration.py`, `recorder.py`, `mouse.py`) import zero OpenCV/MediaPipe | ≥ 90% unit test coverage on logic modules |
| **NFR-7** | Portability | Windows 10/11 primary (`.exe` target); macOS 12+ and Linux (X11) best effort | Primary CI/test on Windows |
| **NFR-8** | Privacy | Zero network calls, zero telemetry, zero frames written to disk | 0 external connections |
| **NFR-9** | Security | Profiles & configs are data-only JSON; unknown settings, gestures, modes, and keys rejected; sanitized custom-gesture filenames | 0 arbitrary code execution paths |

---

## E. Technical Architecture Summary

*(See [`docs/ARCHITECTURE.md`](ARCHITECTURE.md) for full details.)*

- **Existing Core:** `ThreadedCamera` (daemon capture thread) → main thread (`HandDetector` → `classify()` → `Stabilizer` → `KeyController` → `KeyBackend` + OpenCV HUD).
- **Proposed Additions:**
  - `app.py` refactored to expose `run_session()` for CLI, `gui.py` (CustomTkinter), and `tray.py` (`pystray` + `pynput`).
  - `gestures.py` / `config.py` / `controller.py` extended backward-compatibly for `HandRole`, per-hand bindings, and per-binding tap cooldowns.
  - Additive pure-logic modules: `calibration.py`, `recorder.py`, `mouse.py` (all free of OpenCV imports).
- **No unnecessary frameworks:** Uses standard library (`threading`, `dataclasses`, `json`, `argparse`, `logging`), existing CV stack (`opencv-python`, `cvzone`, `mediapipe==0.10.14`, `numpy`), `pyautogui`, plus minimal focused libraries only where required (`customtkinter`, `pystray`, `Pillow`, `pynput`).

---

## F. Repository Structure

### Existing (`GestureDrive/`)
- `gesturedrive/`: `__init__.py`, `__main__.py`, `app.py`, `camera.py`, `config.py`, `controller.py`, `gestures.py`
- `config/default.json`
- `profiles/`: `hill_climb_racing.json`, `slideshow.json`
- `tests/`: `test_config.py`, `test_controller.py`, `test_gestures.py`
- `docs/`: `PRD.md`, `ARCHITECTURE.md`, `DEVELOPMENT_GUIDE.md`
- Root: `run.py`, `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `README.md`, `.gitignore`

### Planned Additions
- `GestureDrive.spec`, `scripts/build.py` (`PKG-001..002`)
- `gesturedrive/`: `gui.py`, `tray.py`, `calibration.py`, `recorder.py`, `mouse.py`
- `profiles/`: `racing_two_hand.json`, `mouse_control.json`
- `tests/`: `__init__.py`, `conftest.py`, `test_app.py`, `test_camera.py`, `test_gui.py`, `test_tray.py`, `test_two_hand.py`, `test_calibration.py`, `test_recorder.py`, `test_mouse.py`, `test_integration.py`
- `docs/ralph/`: `IMPLEMENTATION_AUDIT.md`, `TASK_INDEX.md`, `DEPENDENCY_GRAPH.md`, `EXECUTION_PLAN.md`, `PROGRESS.md`, `TASKS/*.md`

---

## G. Milestones & Open Questions

| Milestone | Scope | Exit Gate |
|---|---|---|
| **M1: Core + Hardening** | `FR-001..012` + `CORE-001..003` + `FR-013` (`PKG-001..003`) | All unit/CLI/camera tests green; `.exe` built & smoke-tested |
| **M2: Usability** | `GUI-001..008` + `TRAY-001..003` | GUI & tray work cleanly with background `run_session()` |
| **M3: Advanced Input** | `GESTURE-001..005` + `CAL-001..003` + `REC-001..003` | Dual-hand, calibration, and DTW custom gestures verified |
| **M4: Mouse & Release** | `MOUSE-001..004` + `INT-001..003` | Mouse profile, full integration suite, docs, `v2.0.0` `.exe` |

### Open Questions for Human Review
1. Should `pyautogui.FAILSAFE` stay `False` (current code) or be re-enabled / replaced by a dedicated two-hand emergency-stop gesture?
2. Should `GestureDrive.spec` default to `console=True` (needed for `--dry-run`/`--list-profiles` terminal output) or build an additional windowed `--gui` entry?
3. When both hands in two-hand mode are bound to the same physical key, should key-release reference-counting be used so releasing one hand doesn't release the key held by the other?
