# CORE-003: Extract `run_session()` and Fix Per-Binding Tap Cooldown

## 1. Task ID
`CORE-003`

## 2. Title
Refactor `app.py` main loop into reusable `run_session()` and fix per-binding tap cooldown & `process_every` sync

## 3. Objective
Decouple the recognition loop from CLI `argparse` so CLI, GUI (`GUI-006`), and Tray (`TRAY-001`) can run/pause/stop the same engine cleanly, while fixing `KeyController` per-binding tap cooldown (W-3) and `process_every` stabilizer sync (W-4).

## 4. Context
Currently `app.run()` directly reads `argparse.Namespace`, hardcodes `while True:`, and handles `cv2.imshow` keyboard events inline. Also `KeyController._last_tap` is a single global float suppressing transitions between different tap bindings, and `stabilizer.update(raw)` runs on skipped `process_every` frames using stale `last_hands`.

## 5. Dependencies
- `CORE-001`
- `CORE-002`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/app.py`
- Modify: `gesturedrive/controller.py`
- Modify: `tests/test_controller.py`
- Modify: `tests/test_app.py`

## 7. Implementation Requirements
- In `gesturedrive/controller.py`: replace scalar `self._last_tap` with `self._last_taps: Dict[str, float]` keyed by gesture name (or binding key/gesture) so switching between two different `tap` gestures respects each binding's cooldown independently.
- In `gesturedrive/app.py`: extract `run_session(settings, profile, backend, *, stop_event=None, pause_event=None, on_status=None, dry_run=False, camera_factory=ThreadedCamera, detector_factory=HandDetector) -> int`.
- Ensure `stabilizer.update(raw)` only executes on frames where `HandDetector` ran (`frame_i % settings.process_every == 0`) or when paused/reset, preventing stale-frame debounce acceleration.
- Keep `run(args)` as a thin wrapper calling `run_session(...)` so CLI behavior is 100% preserved.
- Guarantee `finally: controller.release_all(); cam.stop(); cv2.destroyAllWindows()` runs on every exit path (including `stop_event.set()`).

## 8. Acceptance Criteria
- [ ] `run_session()` stops cleanly when `stop_event.set()` is triggered and calls `release_all()`.
- [ ] `pause_event` pauses gesture dispatch and calls `release_all()`.
- [ ] Rapidly switching between two different `tap` bindings fires both within `tap_cooldown_ms`, while repeating the *same* `tap` gesture respects cooldown.
- [ ] `process_every=2` advances `Stabilizer` once per processed frame, not twice.
- [ ] Existing CLI flags and behavior remain unchanged.

## 9. Test Requirements
- Add test in `tests/test_controller.py` verifying independent cooldowns for two distinct tap gestures.
- Add tests in `tests/test_app.py` using mocked camera/detector factories verifying `stop_event`, `pause_event`, `on_status` callback, `process_every=2`, and `release_all()` on camera disconnect/exception.

## 10. Edge Cases
- `on_status` callback raises an exception (log and continue or handle cleanly without skipping `release_all()`).
- `stop_event` set before first frame arrives.
- `show_preview=False` with `stop_event` control (clean headless shutdown).

## 11. Constraints
- Maintain backward compatibility with all existing `KeyController` constructor args and tests.
- Do not introduce GUI or tray imports in `app.py` or `controller.py`.

## 12. Definition of Done
- `run_session()` extracted, per-binding tap cooldown and `process_every` sync implemented.
- All `pytest` tests and `ruff check .` pass.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
