"""Settings and game profiles (JSON, validated)."""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Dict, Optional

from .gestures import Gesture

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
VALID_MODES = {"hold", "tap"}


class ConfigError(ValueError):
    """Raised for any invalid settings or profile file."""


@dataclass
class Settings:
    camera_index: int = 0
    frame_width: int = 640
    frame_height: int = 480
    detection_confidence: float = 0.75
    max_hands: int = 1
    stable_frames: int = 3
    no_hand_release_frames: int = 5
    process_every: int = 1
    tap_cooldown_ms: int = 300
    mirror: bool = True
    flip_handedness: bool = False
    show_preview: bool = True

    def validate(self) -> "Settings":
        if not 0.0 < self.detection_confidence <= 1.0:
            raise ConfigError("detection_confidence must be in (0, 1]")
        for name in ("stable_frames", "no_hand_release_frames", "process_every", "max_hands"):
            if getattr(self, name) < 1:
                raise ConfigError(f"{name} must be >= 1")
        if self.tap_cooldown_ms < 0:
            raise ConfigError("tap_cooldown_ms must be >= 0")
        return self

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Settings":
        path = Path(path) if path else ROOT / "config" / "default.json"
        if not path.exists():
            return cls().validate()
        data = _read_json(path)
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ConfigError(f"Unknown setting(s): {', '.join(sorted(unknown))}")
        return cls(**data).validate()


@dataclass(frozen=True)
class Binding:
    key: str
    mode: str = "hold"


@dataclass
class Profile:
    name: str
    bindings: Dict[str, Binding]
    description: str = ""

    @classmethod
    def load(cls, path: Path) -> "Profile":
        data = _read_json(Path(path))
        if "name" not in data or "bindings" not in data:
            raise ConfigError("Profile needs 'name' and 'bindings'")
        valid_gestures = {g.name for g in Gesture}
        bindings: Dict[str, Binding] = {}
        for gesture, spec in data["bindings"].items():
            if gesture not in valid_gestures or gesture == "NONE":
                raise ConfigError(f"Unknown gesture '{gesture}' in profile")
            mode = spec.get("mode", "hold")
            if mode not in VALID_MODES:
                raise ConfigError(f"Invalid mode '{mode}' for {gesture}")
            if not spec.get("key"):
                raise ConfigError(f"Missing 'key' for {gesture}")
            bindings[gesture] = Binding(spec["key"], mode)
        return cls(data["name"], bindings, data.get("description", ""))


def resolve_profile_path(name_or_path: str) -> Path:
    p = Path(name_or_path)
    if p.suffix == ".json" and p.exists():
        return p
    candidate = ROOT / "profiles" / f"{name_or_path}.json"
    if candidate.exists():
        return candidate
    raise ConfigError(f"Profile not found: {name_or_path}")


def list_profiles() -> list[str]:
    return sorted(p.stem for p in (ROOT / "profiles").glob("*.json"))


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {path}: {exc}") from exc
