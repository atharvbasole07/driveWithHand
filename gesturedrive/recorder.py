"""Custom hand gesture landmark recording and normalization (zero OpenCV imports)."""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .config import ROOT, ConfigError
from .gestures import Gesture

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_RESERVED_NAMES = frozenset(g.name for g in Gesture)
VALID_TEMPLATE_KINDS = {"static", "dynamic"}


def custom_gestures_dir() -> Path:
    """Return the directory storing recorded custom gesture templates."""
    return ROOT / "config" / "custom_gestures"


def validate_gesture_name(name: str) -> str:
    """Validate and normalize a custom gesture template name."""
    if not isinstance(name, str):
        raise ConfigError("Custom gesture name must be a string")
    cleaned = name.strip()
    if not _NAME_RE.match(cleaned):
        raise ConfigError(
            "Custom gesture name must be 1-32 alphanumeric, underscore, or hyphen characters"
        )
    if cleaned.upper() in _RESERVED_NAMES:
        raise ConfigError(f"'{cleaned}' is a reserved built-in gesture name")
    return cleaned


def list_custom_gestures(directory: Path | None = None) -> list[str]:
    """List saved custom gesture template names."""
    target = Path(directory) if directory else custom_gestures_dir()
    if not target.exists():
        return []
    return sorted(p.stem for p in target.glob("*.json"))


def normalize_landmarks(lm_list: Sequence[Sequence[float]]) -> np.ndarray:
    """Translate 21 hand landmarks to wrist origin and scale by palm size."""
    if len(lm_list) != 21:
        raise ValueError(f"Expected 21 landmarks, got {len(lm_list)}")
    coords = np.zeros((21, 3), dtype=float)
    for idx, pt in enumerate(lm_list):
        if len(pt) < 2:
            raise ValueError("Each landmark must have at least 2 coordinates")
        coords[idx, 0] = float(pt[0])
        coords[idx, 1] = float(pt[1])
        coords[idx, 2] = float(pt[2]) if len(pt) > 2 else 0.0

    origin = coords[0].copy()
    shifted = coords - origin
    palm_scale = float(np.linalg.norm(shifted[9]))
    if palm_scale <= 1e-6:
        raise ValueError("Degenerate hand landmarks: palm scale is zero")
    return shifted / palm_scale


def resample_sequence(frames: Sequence[np.ndarray], target_frames: int = 30) -> np.ndarray:
    """Linearly resample a sequence of (21, 3) frames to `target_frames`."""
    if target_frames < 1:
        raise ValueError("target_frames must be >= 1")
    if not frames:
        raise ValueError("Cannot resample an empty frame sequence")
    arr = np.asarray(frames, dtype=float)
    if arr.ndim != 3 or arr.shape[1:] != (21, 3):
        raise ValueError(f"Expected shape (N, 21, 3), got {arr.shape}")
    if len(arr) == 1:
        return np.repeat(arr, target_frames, axis=0)
    if len(arr) == target_frames:
        return arr.copy()

    src_t = np.linspace(0.0, 1.0, len(arr))
    dst_t = np.linspace(0.0, 1.0, target_frames)
    flat = arr.reshape(len(arr), -1)
    out = np.empty((target_frames, flat.shape[1]), dtype=float)
    for col in range(flat.shape[1]):
        out[:, col] = np.interp(dst_t, src_t, flat[:, col])
    return out.reshape(target_frames, 21, 3)


@dataclass
class CustomGestureTemplate:
    """Recorded normalized hand landmark template for static or dynamic gestures."""

    name: str
    kind: str
    sequence: list[list[list[float]]]
    created_at: str = ""

    def validate(self) -> CustomGestureTemplate:
        self.name = validate_gesture_name(self.name)
        if self.kind not in VALID_TEMPLATE_KINDS:
            raise ConfigError(f"Invalid template kind '{self.kind}'")
        arr = np.asarray(self.sequence, dtype=float)
        if arr.ndim != 3 or arr.shape[0] < 1 or arr.shape[1:] != (21, 3):
            raise ConfigError("Template sequence must have shape (N >= 1, 21, 3)")
        return self

    def save(self, directory: Path | None = None) -> Path:
        self.validate()
        target_dir = Path(directory) if directory else custom_gestures_dir()
        target = target_dir / f"{self.name}.json"
        payload = {
            "name": self.name,
            "kind": self.kind,
            "created_at": self.created_at or datetime.now(timezone.utc).isoformat(),
            "sequence": self.sequence,
        }
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"Cannot save custom gesture '{self.name}': {exc}") from exc
        return target

    @classmethod
    def load(cls, path: Path) -> CustomGestureTemplate:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Invalid JSON in template {path}: {exc}") from exc
        except OSError as exc:
            raise ConfigError(f"Cannot read template {path}: {exc}") from exc
        if not isinstance(data, dict) or not {"name", "kind", "sequence"}.issubset(data):
            raise ConfigError(f"Template {path} missing required fields")
        return cls(
            name=data["name"],
            kind=data["kind"],
            sequence=data["sequence"],
            created_at=str(data.get("created_at", "")),
        ).validate()

    @staticmethod
    def delete(name: str, directory: Path | None = None) -> bool:
        safe = validate_gesture_name(name)
        target_dir = Path(directory) if directory else custom_gestures_dir()
        target = target_dir / f"{safe}.json"
        if not target.exists():
            return False
        target.unlink()
        return True


class GestureRecorder:
    """State machine recording normalized hand landmark sequences."""

    def __init__(self) -> None:
        self.state = "idle"
        self.name = ""
        self.kind = "dynamic"
        self.target_frames = 30
        self._frames: list[np.ndarray] = []

    def start(self, name: str, kind: str = "dynamic", target_frames: int = 30) -> None:
        self.name = validate_gesture_name(name)
        if kind not in VALID_TEMPLATE_KINDS:
            raise ConfigError(f"Invalid template kind '{kind}'")
        if target_frames < 1:
            raise ValueError("target_frames must be >= 1")
        self.kind = kind
        self.target_frames = 1 if kind == "static" else target_frames
        self._frames = []
        self.state = "recording"

    def add_frame(self, lm_list: Sequence[Sequence[float]]) -> bool:
        if self.state != "recording":
            return False
        try:
            norm = normalize_landmarks(lm_list)
        except ValueError:
            return False
        self._frames.append(norm)
        if self.kind == "static" or len(self._frames) >= self.target_frames:
            self.state = "complete"
        return True

    def finalize(self) -> CustomGestureTemplate:
        if not self._frames:
            raise ValueError("No valid frames were recorded")
        frames_out = 1 if self.kind == "static" else self.target_frames
        resampled = resample_sequence(self._frames, target_frames=frames_out)
        self.state = "complete"
        return CustomGestureTemplate(
            name=self.name,
            kind=self.kind,
            sequence=np.round(resampled, 6).tolist(),
            created_at=datetime.now(timezone.utc).isoformat(),
        ).validate()
