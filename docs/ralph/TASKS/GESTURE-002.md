# GESTURE-002: Extend Profile Schema for Two-Hand Bindings

## 1. Task ID
`GESTURE-002`

## 2. Title
Add optional `hand` filter to `Binding` / `Profile` and ship `profiles/racing_two_hand.json`

## 3. Objective
Extend the JSON profile schema backward-compatibly so bindings can target a specific hand (`"left"` or `"right"`) or either hand (`None`), and provide a ready-to-use two-hand profile.

## 4. Context
Two-hand control needs per-hand bindings (e.g., left hand steering/gas, right hand actions), while all existing single-hand profiles (`hill_climb_racing.json`, `slideshow.json`) must load identically with zero edits.

## 5. Dependencies
- `GESTURE-001`
- `CORE-002`

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/config.py`
- New: `profiles/racing_two_hand.json`
- Modify: `tests/test_config.py`

## 7. Implementation Requirements
- Extend frozen `Binding` dataclass: `key: str`, `mode: str = "hold"`, `hand: Optional[str] = None`.
- Allow optional `"hand"` (`"left"`, `"right"`, `"any"`, or `None`/`omitted`, normalizing `"any"` to `None`); reject invalid `"hand"` values with `ConfigError`.
- Support optional list or dict format if same gesture needs different bindings per hand, OR allow `"LEFT:OPEN_PALM"` / list bindings? **Cleanest backward-compatible schema:** keep `"bindings"` mapping gesture names to either a single binding object `{ "key": ..., "mode": ..., "hand": "left" }` OR a list of binding objects `[{ "key": "a", "hand": "left" }, { "key": "d", "hand": "right" }]` (stored cleanly on `Profile`, e.g. `Profile.bindings` or helper `Profile.get_binding(gesture, hand_role)`!). Specify exact normalized representation cleanly in `Profile`.
- Add `Profile.is_two_hand` property (True if any binding specifies `"left"` or `"right"`).
- Create `profiles/racing_two_hand.json` binding left-hand steering/gas/brake and right-hand actions.

## 8. Acceptance Criteria
- [ ] Existing `hill_climb_racing.json` and `slideshow.json` load identically (`hand=None`).
- [ ] Two-hand profiles with `"hand": "left"` / `"right"` / `"any"` validate cleanly.
- [ ] Same gesture bound separately to left and right hands works cleanly.
- [ ] Invalid `"hand"` values raise `ConfigError`.

## 9. Test Requirements
- Add unit tests in `tests/test_config.py` for single-hand compatibility, `"hand"` validation, invalid `"hand"` rejection, same-gesture-both-hands lookup, and `test_shipped_profiles_are_valid` covering `racing_two_hand.json`.

## 10. Edge Cases
- Profile mixes `"hand": "left"` and omitted `"hand"` bindings.
- Both `"left"` and `None` ("any") binding matching the same gesture (prefer exact hand match over `"any"`).

## 11. Constraints
- Maintain backward compatibility for existing `Profile.bindings` consumers and tests.

## 12. Definition of Done
- Schema extended, `profiles/racing_two_hand.json` created, `pytest` and `ruff check .` pass.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
