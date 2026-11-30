# GESTURE-003: Extend KeyController for Two-Hand Routing

## 1. Task ID
`GESTURE-003`

## 2. Title
Extend `KeyController` to track held keys and gesture state independently per `HandRole`

## 3. Objective
Update `gesturedrive/controller.py` so `KeyController` can manage active gestures and held keys independently for `HandRole.LEFT` and `HandRole.RIGHT` while preserving 100% compatibility with single-hand `apply(gesture)` calls.

## 4. Context
Currently `KeyController` stores scalar `self.active` and `self._held`. Two-hand profiles require holding a left-hand key (e.g., steering) while tapping or holding a right-hand key simultaneously.

## 5. Dependencies
- `GESTURE-001`
- `GESTURE-002`
- `CORE-003`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/controller.py`
- Modify: `tests/test_controller.py`

## 7. Implementation Requirements
- Track `_active: Dict[Optional[HandRole], Gesture]` and `_held: Dict[Optional[HandRole], Optional[str]]` (preserving `active` property returning single-hand or primary slot for backward compatibility).
- Update `apply(self, gesture: Gesture, hand_role: Optional[HandRole] = None) -> None`:
  - Resolve matching `Binding` for `(gesture, hand_role)`.
  - Release only the key previously held by `hand_role` before pressing the new key for `hand_role`.
  - Respect per-binding tap cooldown independently across hands.
- Add `release_hand(self, hand_role: Optional[HandRole]) -> None`.
- Ensure `release_all()` releases held keys across all hand slots and resets all active states to `Gesture.NONE`.
- Reference-count (or guard) physical `key_up` if both hands happen to hold the exact same key string simultaneously.

## 8. Acceptance Criteria
- [ ] Left and right hands hold distinct keys simultaneously without interfering.
- [ ] Releasing left hand keeps right hand's held key down.
- [ ] `release_all()` frees keys from both hands.
- [ ] Calling `apply(gesture)` with no `hand_role` passes all existing `test_controller.py` tests unchanged.

## 9. Test Requirements
- Add unit tests in `tests/test_controller.py` for: simultaneous dual holds, releasing one hand only, `release_all()`, independent tap cooldowns per hand, and shared-key refcount safety.

## 10. Edge Cases
- Both hands simultaneously bound to and holding `"space"`, then one hand switches to `NONE` (do not send `key_up("space")` while the other hand still holds `"space"`!).
- `release_hand()` called when that hand holds nothing.

## 11. Constraints
- Zero OpenCV imports; `pyautogui` remains lazily imported inside `PyAutoGUIBackend`.

## 12. Definition of Done
- `KeyController` supports per-hand routing safely.
- All existing and new `pytest` tests and `ruff check .` pass.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
