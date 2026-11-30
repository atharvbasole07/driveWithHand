# CORE-002: Harden Settings and Profile Schema/Key Validation

## 1. Task ID
`CORE-002`

## 2. Title
Harden `Settings` and `Profile` schema, type, bounds, and key-name validation in `config.py`

## 3. Objective
Close validation gaps identified in the audit (W-2) so malformed JSON root types, invalid types/bounds in `Settings`, and unknown key names in `Profile` all raise `ConfigError` cleanly.

## 4. Context
Currently `Settings.validate()` does not check `frame_width > 0`, `frame_height > 0`, `camera_index >= 0`, or JSON value types (`bool` vs `int`, list vs dict). `Profile.load()` only checks `if not spec.get("key"):`, allowing invalid key strings that fail later at runtime in PyAutoGUI and violating PRD NFR-9 ("Unknown keys/gestures are rejected").

## 5. Dependencies
- `AUDIT-000` (DONE)

## 6. Files/Areas Likely to Change
- Modify: `gesturedrive/config.py`
- Modify: `tests/test_config.py`

## 7. Implementation Requirements
- Define a pure-Python `VALID_KEYS` `frozenset[str]` constant in `config.py` (matching PyAutoGUI accepted key names: `a`–`z`, `0`–`9`, `f1`–`f24`, arrows, `space`, `enter`, `esc`, `escape`, `tab`, `backspace`, `shift`, `ctrl`, `alt`, etc.) without importing `pyautogui`.
- In `Settings.load()`: verify `_read_json()` returns a `dict`, validate field types (remember `isinstance(True, int)` is `True` in Python, so reject `bool` for `int`/`float` fields!), and wrap `TypeError` into `ConfigError`.
- In `Settings.validate()`: enforce `camera_index >= 0`, `frame_width > 0`, `frame_height > 0`, `detection_confidence` in `(0, 1]`, integer/float bounds on remaining fields.
- In `Profile.load()`: verify root JSON is a `dict`, `name` is a non-empty `str`, `bindings` is a `dict`, each binding value is a `dict`, and `key` (normalized lowercase or exact match) is in `VALID_KEYS`, raising `ConfigError` otherwise.

## 8. Acceptance Criteria
- [ ] Unknown PyAutoGUI key names in profiles raise `ConfigError`.
- [ ] Non-dict JSON (`[]`, `"abc"`), negative `camera_index`, non-positive resolution, and wrong field types raise `ConfigError`.
- [ ] Existing shipped profiles (`hill_climb_racing.json`, `slideshow.json`) and `config/default.json` continue to pass validation.
- [ ] `config.py` imports zero OpenCV, MediaPipe, or PyAutoGUI modules.

## 9. Test Requirements
- Add unit tests in `tests/test_config.py` for: invalid key name, empty name, non-dict JSON root, bool-as-int rejection, negative `camera_index`, zero `frame_width`/`frame_height`.

## 10. Edge Cases
- Uppercase key name like `"ESC"` vs `"esc"` (decide normalize to `.lower()` or require lowercase; document clearly and test).
- `bool` values passed for integer fields like `"stable_frames": true`.
- Empty `bindings: {}` (should it be allowed or rejected? Keep consistent with existing behavior unless explicitly invalid).

## 11. Constraints
- Do not import `pyautogui` in `config.py` (keeps tests fast and headless-safe).
- Preserve existing `ConfigError` exception class and public signatures.

## 12. Definition of Done
- Validation hardened in `gesturedrive/config.py`.
- All new and existing `pytest` tests pass; `ruff check .` passes.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
