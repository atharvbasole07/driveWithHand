# GestureDrive — Ralph Task Index

**Total Tasks:** 36 (`1 DONE`, `35 NOT_STARTED`)  
**Phases:** 9 (Phase 0 through Phase 8)

## Status Legend
- `DONE` — Implemented, verified, tests & lint passing.
- `IN_PROGRESS` — Currently active in Ralph Loop.
- `NOT_STARTED` — Ready or waiting on dependencies.
- `BLOCKED` — Waiting on human checkpoint or external blocker.

---

## Phase 0: Repository Audit & Planning
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `AUDIT-000` | Repository audit, PRD finalization & Ralph setup | P0 | `DONE` | None | *(planning phase)* |

## Phase 1: Core Verification, Hardening & Packaging
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `CORE-001` | Add unit tests for CLI, HUD, camera & DryRunBackend | P1 | `NOT_STARTED` | `AUDIT-000` | [CORE-001.md](TASKS/CORE-001.md) |
| `CORE-002` | Harden Settings & Profile schema/key validation | P1 | `NOT_STARTED` | `AUDIT-000` | [CORE-002.md](TASKS/CORE-002.md) |
| `CORE-003` | Extract `run_session()` & fix per-binding tap cooldown | P1 | `NOT_STARTED` | `CORE-001`, `CORE-002` | [CORE-003.md](TASKS/CORE-003.md) |
| `PKG-001` | Create `GestureDrive.spec` PyInstaller configuration | P1 | `NOT_STARTED` | `AUDIT-000` | [PKG-001.md](TASKS/PKG-001.md) |
| `PKG-002` | Create `scripts/build.py` build & smoke-test script | P1 | `NOT_STARTED` | `PKG-001` | [PKG-002.md](TASKS/PKG-002.md) |
| `PKG-003` | Verify frozen `.exe` paths & update packaging docs | P1 | `NOT_STARTED` | `PKG-002`, `CORE-003` | [PKG-003.md](TASKS/PKG-003.md) |

## Phase 2: Settings GUI (`FR-14`)
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `GUI-001` | Create GUI application entry point (`--gui`) | P2 | `NOT_STARTED` | `AUDIT-000` | [GUI-001.md](TASKS/GUI-001.md) |
| `GUI-002` | Implement profile dropdown & bindings viewer | P2 | `NOT_STARTED` | `GUI-001` | [GUI-002.md](TASKS/GUI-002.md) |
| `GUI-003` | Implement configuration loading, save & reset in GUI | P2 | `NOT_STARTED` | `GUI-001`, `CORE-002` | [GUI-003.md](TASKS/GUI-003.md) |
| `GUI-004` | Implement settings sliders & toggle switches | P2 | `NOT_STARTED` | `GUI-003` | [GUI-004.md](TASKS/GUI-004.md) |
| `GUI-005` | Implement key remapping UI & capture dialog | P2 | `NOT_STARTED` | `GUI-002`, `CORE-002` | [GUI-005.md](TASKS/GUI-005.md) |
| `GUI-006` | Implement background start/stop/pause engine controls | P2 | `NOT_STARTED` | `GUI-002`, `GUI-004`, `CORE-003` | [GUI-006.md](TASKS/GUI-006.md) |
| `GUI-007` | Add GUI validation, confirmation & error handling | P2 | `NOT_STARTED` | `GUI-004`, `GUI-005`, `GUI-006` | [GUI-007.md](TASKS/GUI-007.md) |
| `GUI-008` | Add headless GUI unit & integration tests | P2 | `NOT_STARTED` | `GUI-007` | [GUI-008.md](TASKS/GUI-008.md) |

## Phase 3: System Tray & Global Hotkeys (`FR-15`)
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `TRAY-001` | Implement system tray icon & menu (`--tray`) | P2 | `NOT_STARTED` | `GUI-006` | [TRAY-001.md](TASKS/TRAY-001.md) |
| `TRAY-002` | Implement configurable global hotkey toggle | P2 | `NOT_STARTED` | `TRAY-001`, `CORE-002` | [TRAY-002.md](TASKS/TRAY-002.md) |
| `TRAY-003` | Add mocked tray & global hotkey tests | P2 | `NOT_STARTED` | `TRAY-002` | [TRAY-003.md](TASKS/TRAY-003.md) |

## Phase 4: Two-Hand Gesture Support (`FR-16`)
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `GESTURE-001` | Add `HandRole` & dual-hand classification/stabilizers | P2 | `NOT_STARTED` | `CORE-003` | [GESTURE-001.md](TASKS/GESTURE-001.md) |
| `GESTURE-002` | Extend `Profile` / `Binding` schema for `hand` field | P2 | `NOT_STARTED` | `GESTURE-001`, `CORE-002` | [GESTURE-002.md](TASKS/GESTURE-002.md) |
| `GESTURE-003` | Extend `KeyController` for per-hand held-key routing | P2 | `NOT_STARTED` | `GESTURE-001`, `GESTURE-002`, `CORE-003` | [GESTURE-003.md](TASKS/GESTURE-003.md) |
| `GESTURE-004` | Integrate two-hand processing & HUD in `app.py` | P2 | `NOT_STARTED` | `GESTURE-003` | [GESTURE-004.md](TASKS/GESTURE-004.md) |
| `GESTURE-005` | Add two-hand unit & regression test suite | P2 | `NOT_STARTED` | `GESTURE-004` | [GESTURE-005.md](TASKS/GESTURE-005.md) |

## Phase 5: Gesture Calibration (`FR-17`)
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `CAL-001` | Implement landmark feature extraction & calibration capture | P2 | `NOT_STARTED` | `GESTURE-001` | [CAL-001.md](TASKS/CAL-001.md) |
| `CAL-002` | Implement `CalibratedClassifier` & `--calibration` flag | P2 | `NOT_STARTED` | `CAL-001` | [CAL-002.md](TASKS/CAL-002.md) |
| `CAL-003` | Integrate calibration wizard in GUI & add tests | P2 | `NOT_STARTED` | `CAL-002`, `GUI-001` | [CAL-003.md](TASKS/CAL-003.md) |

## Phase 6: Custom Gesture Recording (`FR-18`)
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `REC-001` | Implement landmark normalization, resampling & recording | P2 | `NOT_STARTED` | `GESTURE-001` | [REC-001.md](TASKS/REC-001.md) |
| `REC-002` | Implement DTW/Euclidean matcher & profile integration | P2 | `NOT_STARTED` | `REC-001`, `GESTURE-002` | [REC-002.md](TASKS/REC-002.md) |
| `REC-003` | Integrate custom gesture GUI manager & add tests | P2 | `NOT_STARTED` | `REC-002`, `GUI-001` | [REC-003.md](TASKS/REC-003.md) |

## Phase 7: Mouse-Control Support (`FR-19`)
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `MOUSE-001` | Implement `MouseBackend` protocol & dry-run/PyAutoGUI backends | P2 | `NOT_STARTED` | `CORE-003` | [MOUSE-001.md](TASKS/MOUSE-001.md) |
| `MOUSE-002` | Implement index-tip cursor mapping with EMA smoothing | P2 | `NOT_STARTED` | `MOUSE-001` | [MOUSE-002.md](TASKS/MOUSE-002.md) |
| `MOUSE-003` | Implement pinch state machine (click, drag, right-click) | P2 | `NOT_STARTED` | `MOUSE-002` | [MOUSE-003.md](TASKS/MOUSE-003.md) |
| `MOUSE-004` | Add `mouse_control.json`, app-loop integration & tests | P2 | `NOT_STARTED` | `MOUSE-003`, `CORE-002` | [MOUSE-004.md](TASKS/MOUSE-004.md) |

## Phase 8: Integration & Final Verification
| Task ID | Title | Priority | Status | Dependencies | Spec |
|---|---|---|---|---|---|
| `INT-001` | Create end-to-end integration test suite & verify coverage | P1 | `NOT_STARTED` | `PKG-003`, `GUI-008`, `TRAY-003`, `GESTURE-005`, `CAL-003`, `REC-003`, `MOUSE-004` | [INT-001.md](TASKS/INT-001.md) |
| `INT-002` | Finalize README, PRD, ARCHITECTURE & DEVELOPMENT_GUIDE | P1 | `NOT_STARTED` | `INT-001` | [INT-002.md](TASKS/INT-002.md) |
| `INT-003` | Final release preparation (`v2.0.0`, `CHANGELOG.md`, `.exe`) | P1 | `NOT_STARTED` | `INT-001`, `INT-002`, `PKG-002` | [INT-003.md](TASKS/INT-003.md) |
