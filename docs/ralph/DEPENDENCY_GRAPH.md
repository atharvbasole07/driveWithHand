# GestureDrive — Task Dependency Graph

## 1. Full Dependency Flowchart

```mermaid
flowchart TD
    AUDIT["AUDIT-000: Audit & PRD"]

    subgraph Phase1["Phase 1: Core Hardening & Packaging"]
        CORE1["CORE-001: CLI/HUD/Camera Tests"]
        CORE2["CORE-002: Config & Key Validation"]
        CORE3["CORE-003: run_session & Tap Cooldown"]
        PKG1["PKG-001: PyInstaller Spec"]
        PKG2["PKG-002: Build & Smoke Script"]
        PKG3["PKG-003: Frozen Verification & Docs"]
    end

    subgraph Phase2["Phase 2: Settings GUI"]
        GUI1["GUI-001: GUI Entry Point"]
        GUI2["GUI-002: Profile Dropdown"]
        GUI3["GUI-003: Config Load/Save"]
        GUI4["GUI-004: Settings Sliders"]
        GUI5["GUI-005: Key Remapping"]
        GUI6["GUI-006: Start/Stop Controls"]
        GUI7["GUI-007: Validation & Errors"]
        GUI8["GUI-008: GUI Tests"]
    end

    subgraph Phase3["Phase 3: System Tray & Hotkeys"]
        TRAY1["TRAY-001: Tray Icon & Menu"]
        TRAY2["TRAY-002: Global Hotkey"]
        TRAY3["TRAY-003: Tray Tests"]
    end

    subgraph Phase4["Phase 4: Two-Hand Support"]
        GES1["GESTURE-001: HandRole & Dual Detection"]
        GES2["GESTURE-002: Two-Hand Profile Schema"]
        GES3["GESTURE-003: Per-Hand KeyController"]
        GES4["GESTURE-004: App Loop Integration"]
        GES5["GESTURE-005: Two-Hand Tests"]
    end

    subgraph Phase5["Phase 5: Calibration"]
        CAL1["CAL-001: Calibration Capture"]
        CAL2["CAL-002: Calibrated Classifier"]
        CAL3["CAL-003: Calibration GUI & Tests"]
    end

    subgraph Phase6["Phase 6: Custom Gestures"]
        REC1["REC-001: Landmark Recording"]
        REC2["REC-002: DTW Matching Engine"]
        REC3["REC-003: Recording GUI & Tests"]
    end

    subgraph Phase7["Phase 7: Mouse Control"]
        MOU1["MOUSE-001: MouseBackend Protocol"]
        MOU2["MOUSE-002: Cursor Mapping & EMA"]
        MOU3["MOUSE-003: Pinch Click & Drag"]
        MOU4["MOUSE-004: Mouse Profile & Tests"]
    end

    subgraph Phase8["Phase 8: Integration & Release"]
        INT1["INT-001: Integration Test Suite"]
        INT2["INT-002: Docs Finalization"]
        INT3["INT-003: Release v2.0.0"]
    end

    AUDIT --> CORE1
    AUDIT --> CORE2
    AUDIT --> PKG1
    AUDIT --> GUI1

    CORE1 --> CORE3
    CORE2 --> CORE3

    PKG1 --> PKG2
    PKG2 --> PKG3
    CORE3 --> PKG3

    GUI1 --> GUI2
    GUI1 --> GUI3
    CORE2 --> GUI3
    GUI3 --> GUI4
    GUI2 --> GUI5
    CORE2 --> GUI5
    GUI2 --> GUI6
    GUI4 --> GUI6
    CORE3 --> GUI6
    GUI4 --> GUI7
    GUI5 --> GUI7
    GUI6 --> GUI7
    GUI7 --> GUI8

    GUI6 --> TRAY1
    TRAY1 --> TRAY2
    CORE2 --> TRAY2
    TRAY2 --> TRAY3

    CORE3 --> GES1
    GES1 --> GES2
    CORE2 --> GES2
    GES1 --> GES3
    GES2 --> GES3
    CORE3 --> GES3
    GES3 --> GES4
    GES4 --> GES5

    GES1 --> CAL1
    CAL1 --> CAL2
    CAL2 --> CAL3
    GUI1 --> CAL3

    GES1 --> REC1
    REC1 --> REC2
    GES2 --> REC2
    REC2 --> REC3
    GUI1 --> REC3

    CORE3 --> MOU1
    MOU1 --> MOU2
    MOU2 --> MOU3
    MOU3 --> MOU4
    CORE2 --> MOU4

    PKG3 --> INT1
    GUI8 --> INT1
    TRAY3 --> INT1
    GES5 --> INT1
    CAL3 --> INT1
    REC3 --> INT1
    MOU4 --> INT1
    INT1 --> INT2
    INT1 --> INT3
    INT2 --> INT3
    PKG2 --> INT3
```

---

## 2. Critical Path
The longest sequential dependency chain (14 tasks):
```text
AUDIT-000 → CORE-001/002 → CORE-003 → GUI-006 → GUI-007 → GUI-008 → INT-001 → INT-002 → INT-003
```
*(Or via Tray: `AUDIT-000 → CORE-001/002 → CORE-003 → GUI-006 → TRAY-001 → TRAY-002 → TRAY-003 → INT-001 → INT-002 → INT-003` — 11 steps.)*

## 3. Parallelization Opportunities
- **Immediately after `AUDIT-000`:** `CORE-001`, `CORE-002`, `PKG-001`, and `GUI-001` have zero mutual conflicts and can run in parallel.
- **After `GUI-001` + `CORE-002`:** `GUI-002`, `GUI-003`, and `GUI-005` can progress concurrently.
- **After `CORE-003`:** Four major tracks unlock simultaneously:
  1. `GUI-006` → `TRAY-001..003`
  2. `GESTURE-001..005`
  3. `MOUSE-001..004`
  4. `PKG-003`
- **After `GESTURE-001`:** `CAL-001..002` and `REC-001` are completely independent of each other.

## 4. Key Blocking Dependencies
| Blocker | Blocks | Why |
|---|---|---|
| `CORE-002` | `CORE-003`, `GUI-003`, `GUI-005`, `TRAY-002`, `GESTURE-002`, `MOUSE-004` | Establishes unified config/key validation so UI and schema extensions don't duplicate rules. |
| `CORE-003` | `PKG-003`, `GUI-006`, `GESTURE-001`, `GESTURE-003`, `MOUSE-001` | Extracts reusable `run_session()` and fixes per-binding tap cooldown before GUI, two-hand, and mouse integrate with the loop. |
| `GUI-006` | `TRAY-001` | Tray shares background `run_session()` lifecycle management with GUI. |
| `GESTURE-001` | `GESTURE-002`, `CAL-001`, `REC-001` | Exposes structured hand-role and landmark extraction cleanly. |
