# GestureDrive — Ralph Loop Execution Plan

## 1. Overview
This plan sequences **35 remaining implementation tasks** across **8 implementation phases** (after Phase 0 planning) so an AI coding agent can execute one focused, independently testable task per Ralph Loop iteration.

---

## 2. Ralph Loop Iteration Rules
Every iteration MUST follow these 12 steps strictly:
1. Read `docs/ralph/TASKS/<TASK-ID>.md`.
2. Inspect the current repository state.
3. Verify all listed dependencies are marked `DONE` in `docs/ralph/PROGRESS.md`.
4. Inspect only the files relevant to `<TASK-ID>`.
5. Write or update unit tests first (where testable without hardware).
6. Implement **only** `<TASK-ID>` — do not combine unrelated tasks.
7. Run `pytest` and verify 100% pass rate.
8. Run `ruff check .` and verify zero lint errors.
9. Verify every Acceptance Criterion and Definition of Done item.
10. Review `git diff` to ensure tight scope and no secrets/unrelated changes.
11. Update `docs/ralph/PROGRESS.md` and `docs/ralph/TASK_INDEX.md` status to `DONE`.
12. Create a focused git checkpoint commit on the development/feature branch.

**Hard Prohibitions:**
- Never implement multiple unrelated tasks in one iteration.
- Never mark a task `DONE` if tests or `ruff` fail.
- Never hide failures, relax assertions, or bypass tests.
- Never modify working core behavior unnecessarily.
- Never commit directly to `main`.

---

## 3. Git Strategy
- `main`: Protected release branch; merged only at verified release checkpoints.
- `develop`: Active integration branch created from `main` before Phase 1 starts.
- Task branches: `feat/<task-id>-<short-slug>` (e.g., `feat/core-001-core-tests`, `feat/gui-001-entry-point`) branched from `develop` and merged back after `pytest` + `ruff check .` pass.
- Commit convention: `<type>(<TASK-ID>): <concise summary>` (e.g., `test(CORE-001): add CLI, HUD, and camera unit tests`).
- Never commit `.env`, credentials, `__pycache__/`, `build/`, `dist/`, or temporary scratch files.

---

## 4. Phased Execution Plan

### Phase 0: Repository Audit & Planning — `DONE`
- **Objective:** Audit existing source code, finalize PRD, decompose tasks, map dependencies.
- **Tasks:** `AUDIT-000` (`DONE`)
- **Output:** `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT_GUIDE.md`, `docs/ralph/*`
- **Human Review Checkpoint #1:** **Final PRD & Plan Approval** (required before Phase 1 begins).

### Phase 1: Core Verification, Hardening & Packaging
- **Objective:** Close `NEEDS_REVIEW` test gaps, harden config validation, extract reusable `run_session()`, and produce a reproducible PyInstaller `.exe`.
- **Tasks:** `CORE-001`, `CORE-002`, `CORE-003`, `PKG-001`, `PKG-002`, `PKG-003`
- **Dependencies:** Phase 0 approval
- **Expected Output:** `tests/test_app.py`, `tests/test_camera.py`, `tests/conftest.py`, hardened `config.py`/`controller.py`/`app.py`, `GestureDrive.spec`, `scripts/build.py`, `dist/GestureDrive.exe`.
- **Testing Requirements:** All existing 25 tests + new CLI/HUD/camera/validation/cooldown tests pass; `scripts/build.py` smoke tests (`--version`, `--list-profiles`) pass.
- **Human Review Checkpoint #2 (Architecture Changes):** Approve `run_session()` refactor (`CORE-003`) and validation changes (`CORE-002`).
- **Human Review Checkpoint #3 (Packaging Completion):** Verify `dist/GestureDrive.exe` runs `--list-profiles` and `--dry-run` on Windows.

### Phase 2: Settings GUI (`FR-14`)
- **Objective:** Build CustomTkinter desktop control panel (`--gui`).
- **Tasks:** `GUI-001` → `GUI-002` / `GUI-003` → `GUI-004` / `GUI-005` → `GUI-006` → `GUI-007` → `GUI-008`
- **Dependencies:** `AUDIT-000`, `CORE-002` (`GUI-003`, `GUI-005`), `CORE-003` (`GUI-006`)
- **Expected Output:** `gesturedrive/gui.py`, `--gui` flag, `tests/test_gui.py`.
- **Testing Requirements:** Headless mocked GUI suite passes with ≥ 90% coverage of `gui.py`; manual UI walkthrough.
- **Human Review Checkpoint #4 (GUI Completion):** Review GUI layout, key remapping UX, and safe background start/stop.

### Phase 3: System Tray & Global Hotkeys (`FR-15`)
- **Objective:** Enable unobtrusive `--tray` mode and OS-wide pause/resume shortcut.
- **Tasks:** `TRAY-001` → `TRAY-002` → `TRAY-003`
- **Dependencies:** `GUI-006`, `CORE-002`
- **Expected Output:** `gesturedrive/tray.py`, `--tray` flag, `global_hotkey` setting, `tests/test_tray.py`.
- **Testing Requirements:** Mocked `pystray`/`pynput` suite passes (≥ 85% coverage) + manual Windows tray/hotkey test.
- **Human Review Checkpoint:** Included before moving to Phase 4 or batched with M2 sign-off.

### Phase 4: Two-Hand Gesture Support (`FR-16`)
- **Objective:** Support dual-hand detection, per-hand bindings, and per-hand held keys without regressing single-hand profiles.
- **Tasks:** `GESTURE-001` → `GESTURE-002` → `GESTURE-003` → `GESTURE-004` → `GESTURE-005`
- **Dependencies:** `CORE-002`, `CORE-003`
- **Expected Output:** `HandRole`/`HandState`, optional `"hand"` field in `Binding`, `profiles/racing_two_hand.json`, dual-hand `KeyController` & HUD, `tests/test_two_hand.py`.
- **Testing Requirements:** Unit + regression tests proving zero change for single-hand profiles.
- **Human Review Checkpoint #5 (Two-Hand Implementation):** Review dual-hand UX, mirror handedness behavior, and profile schema.

### Phase 5: Gesture Calibration (`FR-17`)
- **Objective:** Per-user hand-geometry threshold calibration (`gesturedrive/calibration.py`).
- **Tasks:** `CAL-001` → `CAL-002` → `CAL-003`
- **Dependencies:** `GESTURE-001`, `GUI-001` (`CAL-003`)
- **Expected Output:** `gesturedrive/calibration.py`, `--calibration` flag, GUI calibration dialog, `tests/test_calibration.py`.
- **Testing Requirements:** Feature math, stats, JSON roundtrip, and fallback tests pass headlessly.

### Phase 6: Custom Gesture Recording (`FR-18`)
- **Objective:** Record, normalize, and match custom static/dynamic gestures via DTW (`gesturedrive/recorder.py`).
- **Tasks:** `REC-001` → `REC-002` → `REC-003`
- **Dependencies:** `GESTURE-001`, `GESTURE-002`, `GUI-001` (`REC-003`)
- **Expected Output:** `gesturedrive/recorder.py`, `config/custom_gestures/`, GUI recording manager, `tests/test_recorder.py`.
- **Testing Requirements:** Normalization, resampling, DTW accuracy, threshold rejection, and filename sanitization tests pass.
- **Human Review Checkpoint #6 (Calibration & Custom Gestures):** Review live webcam accuracy, DTW latency, and wizard UX.

### Phase 7: Mouse-Control Support (`FR-19`)
- **Objective:** Index-finger cursor control and pinch click/drag/right-click (`gesturedrive/mouse.py`).
- **Tasks:** `MOUSE-001` → `MOUSE-002` → `MOUSE-003` → `MOUSE-004`
- **Dependencies:** `CORE-002`, `CORE-003`
- **Expected Output:** `gesturedrive/mouse.py`, `profiles/mouse_control.json`, mouse settings, `tests/test_mouse.py`.
- **Testing Requirements:** EMA smoothing, dead zone, normalized pinch state machine, drag release on hand loss, and `--dry-run` tests pass.

### Phase 8: Integration & Final Verification
- **Objective:** End-to-end verification, documentation synchronization, and `v2.0.0` executable release.
- **Tasks:** `INT-001` → `INT-002` → `INT-003`
- **Dependencies:** All Phases 1–7
- **Expected Output:** `tests/test_integration.py`, updated docs, `CHANGELOG.md`, `v2.0.0` tag & `dist/GestureDrive.exe`.
- **Testing Requirements:** Full `pytest`, `ruff check .`, ≥ 90% pure-logic coverage, PyInstaller build + smoke tests, full manual checklist.
- **Human Review Checkpoint #7 (Final Release):** Approve `v2.0.0` release and merge `develop` → `main`.

---

## 5. Recommended Execution Order (Sequential + Parallel Batches)
1. **Batch 1 (Parallel):** `CORE-001`, `CORE-002`, `PKG-001`, `GUI-001`
2. **Batch 2:** `CORE-003`, `PKG-002`, `GUI-002`, `GUI-003`
3. **Batch 3:** `PKG-003` *(Checkpoint #2 & #3)*, `GUI-004`, `GUI-005`, `GESTURE-001`, `MOUSE-001`
4. **Batch 4:** `GUI-006`, `GESTURE-002`, `CAL-001`, `REC-001`, `MOUSE-002`
5. **Batch 5:** `GUI-007`, `TRAY-001`, `GESTURE-003`, `CAL-002`, `REC-002`, `MOUSE-003`
6. **Batch 6:** `GUI-008` *(Checkpoint #4)*, `TRAY-002`, `GESTURE-004`, `CAL-003`, `REC-003`, `MOUSE-004`
7. **Batch 7:** `TRAY-003`, `GESTURE-005` *(Checkpoint #5 & #6)*
8. **Batch 8 (Sequential):** `INT-001` → `INT-002` → `INT-003` *(Checkpoint #7)*
