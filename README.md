# GestureDrive

Control games and apps with hand gestures through your webcam. Real-time, CPU-only, configurable by JSON profiles.

Built with Python, OpenCV, MediaPipe (via cvzone) and PyAutoGUI.

## Quick start

```bash
pip install -r requirements.txt
python -m gesturedrive --dry-run          # try it safely first
python -m gesturedrive                    # Hill Climb Racing profile
python -m gesturedrive -p slideshow       # presentation profile
```

Click the game window so it receives the keys. In the camera window: **q** quits, **p** pauses.

## Built-in profiles

| Profile | Gestures |
|---|---|
| `hill_climb_racing` | Open palm = gas, fist = brake, thumbs up = Esc |
| `slideshow` | Peace = next slide, point = previous, fist = black screen |

## Options

```
-p, --profile NAME     profile name or .json path
-c, --config FILE      settings file (default config/default.json)
--camera N             camera index
--dry-run              log key events, send nothing
--no-preview           hide the window
--list-profiles
-v, --verbose
```

## Project layout

```
GestureDrive/
├── gesturedrive/     # source (gestures, config, controller, camera, app)
├── profiles/         # game/app profiles (JSON)
├── config/           # tunable settings
├── tests/            # pytest unit tests
├── docs/
│   ├── PRD.md                  # requirements, scope, milestones
│   ├── ARCHITECTURE.md         # how it works inside
│   └── DEVELOPMENT_GUIDE.md    # how to work on it
└── run.py            # entry point / PyInstaller target
```

## Documentation
- **What and why:** [`docs/PRD.md`](docs/PRD.md)
- **How it's built:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
- **How to contribute / next steps:** [`docs/DEVELOPMENT_GUIDE.md`](docs/DEVELOPMENT_GUIDE.md)

## Tests
```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

## Build Standalone Executable
```bash
python scripts/build.py
# produces dist/GestureDrive.exe and runs CLI smoke tests
```
