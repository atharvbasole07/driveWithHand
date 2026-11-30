# MOUSE-001: MouseBackend Protocol and Implementations

## 1. Task ID
`MOUSE-001`

## 2. Title
Create `MouseBackend` protocol, `PyAutoGUIMouseBackend`, and `DryRunMouseBackend` (`gesturedrive/mouse.py`)

## 3. Objective
Establish the swappable mouse-output abstraction (`MouseBackend`) mirroring `KeyBackend` in `controller.py` so cursor movement, clicks, drags, and scrolling can be tested without OS side effects.

## 4. Context
`docs/ARCHITECTURE.md` designates a sibling protocol to `KeyBackend` as the extension point for mouse output (`FR-19`).

## 5. Dependencies
- `CORE-003`

## 6. Files/Areas Likely to Change
- New: `gesturedrive/mouse.py`

## 7. Implementation Requirements
- Define `MouseBackend(Protocol)` with methods: `screen_size() -> tuple[int, int]`, `move_to(x: int, y: int)`, `click()`, `right_click()`, `mouse_down()`, `mouse_up()`, `scroll(amount: int)`.
- Implement `PyAutoGUIMouseBackend` with lazy `import pyautogui` inside `__init__`, clamping `(x, y)` inside `[0, width - 1] × [0, height - 1]`, `PAUSE = 0`, and configurable failsafe handling.
- Implement `DryRunMouseBackend(width=1920, height=1080)` logging `[dry-run] mouse ...` events without touching the OS cursor.
- Zero OpenCV imports in `mouse.py`.

## 8. Acceptance Criteria
- [ ] `MouseBackend` protocol, `PyAutoGUIMouseBackend`, and `DryRunMouseBackend` implemented.
- [ ] Coordinates clamp safely to screen bounds.
- [ ] `--dry-run` imports zero `pyautogui` and moves nothing on screen.

## 9. Test Requirements
- Unit checks for `DryRunMouseBackend` logs and screen bounds clamping (expanded in `MOUSE-004`).

## 10. Edge Cases
- Negative coordinates or coordinates exceeding screen width/height.
- `mouse_up()` called safely even if `mouse_down()` wasn't active.

## 11. Constraints
- Lazy-import `pyautogui` identically to `PyAutoGUIBackend` in `controller.py`.
- Keep `mouse.py` free of OpenCV imports.

## 12. Definition of Done
- `gesturedrive/mouse.py` backend protocol and implementations complete.
- `pytest` and `ruff check .` pass cleanly.
- Task status updated in `PROGRESS.md` and `TASK_INDEX.md`.
