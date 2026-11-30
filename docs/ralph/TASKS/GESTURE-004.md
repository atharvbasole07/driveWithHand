# GESTURE-004: Integrate Two-Hand Processing in Main App Loop

## 1. Task ID
`GESTURE-004`

## 2. Title
Integrate dual-hand detection, stabilization, routing, and HUD in `app.py`

## 3. Objective
Wire `MultiHandStabilizer`, two-hand detection (`maxHands=2`), per-hand `KeyController.apply()`, and dual-hand HUD display inside `gesturedrive/app.py`.

## 4. Context
`GESTURE-001` through `GESTURE-003` built the pure-logic building blocks. Now `run_session()` and `draw_hud()` in `app.py` need to execute two-hand mode whenever `profile.is_two_hand` (or `settings.max_hands >= 2`) is active, while keeping single-hand profiles untouched.

## 5. Dependencies
- `GESTURE-003`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/app.py`
- Modify: `tests/test_app.py`

## 7. Implementation Requirements
- In `run_session()`: determine `two_hand = profile.is_two_hand or settings.max_hands >= 2`. Set `HandDetector(maxHands=2 if two_hand else 1, ...)`.
- In single-hand mode: preserve exact existing path (`last_hands[0]` -> `Stabilizer` -> `controller.apply(stable)`).
- In two-hand mode: extract up to 2 detected hands, resolve `HandRole` via `resolve_hand_role()`, classify each hand's `fingersUp()`, stabilize via `MultiHandStabilizer`, and call `controller.apply(stable_gesture, hand_role=role)` for both `HandRole.LEFT` and `HandRole.RIGHT`.
- Update `draw_hud()` to render `"L:<GESTURE> | R:<GESTURE>"` cleanly when in two-hand mode.
- On pause or exit, call `controller.release_all()` and reset `MultiHandStabilizer`.

## 8. Acceptance Criteria
- [ ] Two-hand profiles automatically track 2 hands even if `config/default.json` has `max_hands: 1`.
- [ ] Single-hand profiles execute single-hand detection (`maxHands=1`) with zero performance penalty.
- [ ] HUD clearly displays left and right hand states in two-hand mode.
- [ ] Losing one hand releases only that hand's held key.

## 9. Test Requirements
- Add mocked `run_session()` integration tests in `tests/test_app.py` verifying 2-hand detection, per-hand `apply()` calls, and dual-hand `draw_hud()`.

## 10. Edge Cases
- Two-hand profile active, but only 1 hand is visible in frame (missing hand stabilizes to `NONE` and releases).
- Both hands classified as same side by MediaPipe.
- Pause toggled while both hands hold keys.

## 11. Constraints
- Maintain ≥ 15 FPS target on CPU in two-hand mode; zero behavior regression for single-hand profiles.

## 12. Definition of Done
- Two-hand integration complete in `app.py`.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
