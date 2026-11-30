"""Per-user hand landmark calibration (pure NumPy/math, zero OpenCV imports)."""
from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import ROOT, ConfigError
from .gestures import Gesture, classify

CALIBRATION_GESTURES: tuple[Gesture, ...] = (
    Gesture.OPEN_PALM,
    Gesture.FIST,
    Gesture.POINT,
    Gesture.PEACE,
    Gesture.THUMBS_UP,
)

_TIP_IDS = (4, 8, 12, 16, 20)
_MCP_PAIRS = ((4, 2), (8, 5), (12, 9), (16, 13), (20, 17))
FEATURE_COUNT = 11


def default_calibration_path() -> Path:
    """Return the default calibration JSON path."""
    return ROOT / "config" / "calibration.json"


def _dist(a: Sequence[float], b: Sequence[float]) -> float:
    dx = float(a[0]) - float(b[0])
    dy = float(a[1]) - float(b[1])
    dz = (float(a[2]) - float(b[2])) if (len(a) > 2 and len(b) > 2) else 0.0
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def extract_hand_features(lm_list: Sequence[Sequence[float]]) -> list[float]:
    """Extract 11 scale- and translation-invariant features from 21 hand landmarks."""
    if len(lm_list) != 21:
        raise ValueError(f"Expected 21 landmarks, got {len(lm_list)}")
    for pt in lm_list:
        if len(pt) < 2:
            raise ValueError("Each landmark must have at least 2 coordinates")

    palm_scale = _dist(lm_list[0], lm_list[9])
    if palm_scale <= 1e-6:
        raise ValueError("Degenerate hand landmarks: palm scale is zero")

    features: list[float] = []
    # 5 tip-to-wrist distances normalized by palm scale
    for tip_id in _TIP_IDS:
        features.append(_dist(lm_list[tip_id], lm_list[0]) / palm_scale)
    # 5 tip-to-MCP/base ratios
    for tip_id, base_id in _MCP_PAIRS:
        features.append(_dist(lm_list[tip_id], lm_list[base_id]) / palm_scale)
    # Thumb-tip to index-MCP normalized distance (helps disambiguate THUMBS_UP vs FIST)
    features.append(_dist(lm_list[4], lm_list[5]) / palm_scale)
    return features


@dataclass
class CalibrationProfile:
    """Per-gesture mean and std feature vectors for a user's hand geometry."""

    stats: dict[str, dict[str, list[float]]]

    def validate(self) -> CalibrationProfile:
        valid_names = {g.name for g in CALIBRATION_GESTURES}
        if not isinstance(self.stats, dict) or not self.stats:
            raise ConfigError("Calibration profile must contain gesture statistics")
        for g_name, entry in self.stats.items():
            if g_name not in valid_names:
                raise ConfigError(f"Unknown calibration gesture '{g_name}'")
            if not isinstance(entry, dict) or "mean" not in entry or "std" not in entry:
                raise ConfigError(f"Calibration entry for '{g_name}' needs 'mean' and 'std'")
            mean = entry["mean"]
            std = entry["std"]
            if (
                not isinstance(mean, list)
                or not isinstance(std, list)
                or len(mean) != FEATURE_COUNT
                or len(std) != FEATURE_COUNT
            ):
                raise ConfigError(f"Calibration vectors for '{g_name}' must have length {FEATURE_COUNT}")
        return self

    def save(self, path: Path | None = None) -> Path:
        self.validate()
        target = Path(path) if path else default_calibration_path()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps({"gestures": self.stats}, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"Cannot write calibration to {target}: {exc}") from exc
        return target

    @classmethod
    def load(cls, path: Path | None = None) -> CalibrationProfile:
        target = Path(path) if path else default_calibration_path()
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Invalid JSON in calibration {target}: {exc}") from exc
        except OSError as exc:
            raise ConfigError(f"Cannot read calibration {target}: {exc}") from exc
        if not isinstance(data, dict) or "gestures" not in data:
            raise ConfigError(f"Calibration file {target} missing 'gestures' object")
        return cls(stats=data["gestures"]).validate()


class CalibrationSession:
    """Stateful step-by-step collector capturing samples for each calibration gesture."""

    def __init__(self, samples_per_gesture: int = 30) -> None:
        if samples_per_gesture < 1:
            raise ValueError("samples_per_gesture must be >= 1")
        self.samples_per_gesture = samples_per_gesture
        self._gesture_idx = 0
        self._samples: dict[str, list[list[float]]] = {g.name: [] for g in CALIBRATION_GESTURES}

    @property
    def is_complete(self) -> bool:
        return self._gesture_idx >= len(CALIBRATION_GESTURES)

    @property
    def current_gesture(self) -> Gesture | None:
        if self.is_complete:
            return None
        return CALIBRATION_GESTURES[self._gesture_idx]

    @property
    def current_count(self) -> int:
        g = self.current_gesture
        return len(self._samples[g.name]) if g is not None else self.samples_per_gesture

    @property
    def overall_progress(self) -> float:
        total_needed = len(CALIBRATION_GESTURES) * self.samples_per_gesture
        collected = sum(len(v) for v in self._samples.values())
        return min(1.0, collected / total_needed)

    def add_sample(self, lm_list: Sequence[Sequence[float]]) -> bool:
        """Record one landmark frame for the current gesture; returns True if accepted."""
        g = self.current_gesture
        if g is None:
            return False
        try:
            feat = extract_hand_features(lm_list)
        except ValueError:
            return False
        buf = self._samples[g.name]
        buf.append(feat)
        if len(buf) >= self.samples_per_gesture:
            self._gesture_idx += 1
        return True

    def build_profile(self) -> CalibrationProfile:
        """Compute per-gesture mean and std vectors across captured samples."""
        if not self.is_complete:
            raise ValueError("Calibration session is not complete yet")
        stats: dict[str, dict[str, list[float]]] = {}
        for g_name, rows in self._samples.items():
            arr = np.asarray(rows, dtype=float)
            stats[g_name] = {
                "mean": [round(float(x), 6) for x in arr.mean(axis=0)],
                "std": [round(float(x), 6) for x in arr.std(axis=0)],
            }
        return CalibrationProfile(stats=stats).validate()


class CalibratedClassifier:
    """Scores live landmarks against a user's CalibrationProfile, with fallback to classify()."""

    def __init__(
        self,
        profile: CalibrationProfile | None = None,
        z_threshold: float = 2.5,
        min_std: float = 0.05,
    ) -> None:
        self.profile = profile
        self.z_threshold = z_threshold
        self.min_std = min_std

    def classify_hand(
        self,
        fingers: Sequence[int],
        lm_list: Sequence[Sequence[float]] | None = None,
    ) -> Gesture:
        """Return calibrated Gesture when within threshold, else fall back to classify(fingers)."""
        if self.profile is None or lm_list is None:
            return classify(fingers)
        try:
            feat = np.asarray(extract_hand_features(lm_list), dtype=float)
        except ValueError:
            return classify(fingers)

        best_name: str | None = None
        best_dist = float("inf")
        for g_name, entry in self.profile.stats.items():
            mean = np.asarray(entry["mean"], dtype=float)
            std = np.maximum(np.asarray(entry["std"], dtype=float), self.min_std)
            dist = float(np.sqrt(np.mean(((feat - mean) / std) ** 2)))
            if dist < best_dist:
                best_dist = dist
                best_name = g_name

        if best_name is not None and best_dist <= self.z_threshold:
            return Gesture[best_name]
        return classify(fingers)
