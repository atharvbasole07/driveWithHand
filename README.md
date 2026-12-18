# GestureDrive

Control games, presentations, and your mouse cursor with hand gestures through your webcam. Real-time, CPU-only, configurable by JSON profiles, with a desktop Settings GUI and system-tray mode.

Built with Python, OpenCV, MediaPipe (via cvzone), PyAutoGUI, CustomTkinter, pystray, and pynput.

## Quick start

```bash
pip install -r requirements.txt
python -m gesturedrive --dry-run          # try CLI safely first (logs only)
python -m gesturedrive                    # Hill Climb Racing profile
python -m gesturedrive -p slideshow       # presentation profile
python -m gesturedrive -p racing_two_hand # dual-hand racing profile
python -m gesturedrive -p mouse_control   # index-tip cursor & pinch clicks
python -m gesturedrive --gui              # desktop Settings & Control GUI
python -m gesturedrive --tray             # minimized system tray + global hotkey
```

Click the target window so it receives input. In the CLI camera window: **q** quits, **p** pauses.

## Built-in profiles

| Profile | Mode | Gestures / Controls |
|---|---|---|
| `hill_climb_racing` | `keyboard` | Open palm = gas (`right`), fist = brake (`left`), thumbs up = Esc (`esc`) |
| `slideshow` | `keyboard` | Peace = next slide (`right`), point = previous (`left`), fist = black screen (`b`) |
| `racing_two_hand` | `keyboard` (2-hand) | Left palm/fist = gas/brake (`right`/`left`); right palm/thumbs-up/peace = nitro/pause/restart (`space`/`esc`/`r`) |
| `mouse_control` | `mouse` | Index tip moves cursor; thumb-index pinch = left click / hold to drag; thumb-middle pinch = right click |

## CLI Options

```
-h, --help                   show help message and exit
-p, --profile PROFILE        profile name or .json path (default: hill_climb_racing)
-c, --config CONFIG          settings JSON (default: config/default.json)
--camera CAMERA              override camera index
--dry-run                    log keys/mouse actions instead of sending OS input
--no-preview                 hide the camera window
--calibration CALIBRATION    path to calibration JSON file
--list-profiles              list available profiles and exit
--gui                        launch the desktop settings GUI
--tray                       run minimized in the system tray
-v, --verbose                enable debug logging
--version                    show program's version number and exit
```

## Project layout

```
GestureDrive/
├── gesturedrive/
│   ├── app.py               # CLI entry point, run_session() loop, HUD
│   ├── calibration.py       # per-user hand-geometry calibration
│   ├── camera.py            # threaded newest-frame webcam capture
│   ├── config.py            # validated Settings & Profile JSON schemas
│   ├── controller.py        # KeyBackend protocol & per-hand KeyController
│   ├── gestures.py          # 5-gesture classifier, HandRole & Stabilizer(s)
│   ├── gui.py               # CustomTkinter Settings, Remapper & Wizards
│   ├── mouse.py             # MouseBackend protocol, CursorMapper & pinch FSM
│   ├── recorder.py          # custom gesture recording & DTW matcher
│   └── tray.py              # pystray system tray & pynput global hotkey
├── profiles/                # game/app/mouse profiles (JSON)
├── config/                  # default.json, calibration & custom gestures
├── scripts/build.py         # PyInstaller build & smoke-test script
├── tests/                   # hardware-free pytest unit & integration suites
├── docs/
│   ├── PRD.md               # requirements, scope, milestones
│   ├── ARCHITECTURE.md      # modules, threading & OpenCV isolation
│   └── DEVELOPMENT_GUIDE.md # setup, testing, packaging & release guide
├── GestureDrive.spec        # PyInstaller single-file spec
└── run.py                   # entry point / PyInstaller target
```

## Documentation
- **What and why:** [`docs/PRD.md`](docs/PRD.md)
- **How it's built:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- **How to contribute / release:** [`docs/DEVELOPMENT_GUIDE.md`](docs/DEVELOPMENT_GUIDE.md)

## Tests
```bash
pip install -r requirements-dev.txt
pytest --cov=gesturedrive --cov-report=term-missing
ruff check .
```

## Build Standalone Executable
```bash
python scripts/build.py
# produces dist/GestureDrive.exe (Windows) and runs CLI smoke tests
```
