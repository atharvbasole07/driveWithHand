"""Settings and game profiles (JSON, validated)."""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .gestures import Gesture, HandRole


def _resolve_root() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


ROOT = _resolve_root()
VALID_MODES = {"hold", "tap"}
VALID_HANDS = {"left", "right", "any"}
VALID_PROFILE_MODES = {"keyboard", "mouse"}

# Pure-Python allowlist matching PyAutoGUI's accepted key names (keeps config.py free of GUI imports).
VALID_KEYS: frozenset[str] = frozenset(
    {
        " ", "!", '"', "#", "$", "%", "&", "'", "(", ")", "*", "+", ",", "-", ".", "/",
        *"0123456789", ":", ";", "<", "=", ">", "?", "@", "[", "\\", "]", "^", "_", "`",
        *"abcdefghijklmnopqrstuvwxyz", "{", "|", "}", "~",
        *(f"f{i}" for i in range(1, 25)),
        *(f"num{i}" for i in range(10)),
        "accept", "add", "alt", "altleft", "altright", "apps", "backspace",
        "browserback", "browserfavorites", "browserforward", "browserhome",
        "browserrefresh", "browsersearch", "browserstop", "capslock", "clear",
        "command", "convert", "ctrl", "ctrlleft", "ctrlright", "decimal",
        "del", "delete", "divide", "down", "end", "enter", "esc", "escape",
        "execute", "final", "fn", "hanguel", "hangul", "hanja", "help", "home",
        "insert", "junja", "kana", "kanji", "launchapp1", "launchapp2",
        "launchmail", "launchmediaselect", "left", "modechange", "multiply",
        "nexttrack", "nonconvert", "numlock", "option", "optionleft", "optionright",
        "pagedown", "pageup", "pause", "pgdn", "pgup", "playpause", "prevtrack",
        "print", "printscreen", "prntscrn", "prtsc", "prtscr", "return", "right",
        "scrolllock", "select", "separator", "shift", "shiftleft", "shiftright",
        "sleep", "space", "stop", "subtract", "tab", "up", "volumedown",
        "volumemute", "volumeup", "win", "winleft", "winright", "yen",
    }
)

_INT_FIELDS = (
    "camera_index",
    "frame_width",
    "frame_height",
    "max_hands",
    "stable_frames",
    "no_hand_release_frames",
    "process_every",
    "tap_cooldown_ms",
    "drag_threshold_ms",
)
_BOOL_FIELDS = ("mirror", "flip_handedness", "show_preview")
_FLOAT_FIELDS = ("detection_confidence", "mouse_smoothing", "mouse_sensitivity", "pinch_threshold")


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
    global_hotkey: str = "<ctrl>+<shift>+g"
    mouse_smoothing: float = 0.35
    mouse_sensitivity: float = 1.2
    pinch_threshold: float = 0.25
    drag_threshold_ms: int = 300

    def validate(self) -> Settings:
        for name in _INT_FIELDS:
            val = getattr(self, name)
            if not isinstance(val, int) or isinstance(val, bool):
                raise ConfigError(f"{name} must be an integer")
        for name in _BOOL_FIELDS:
            if not isinstance(getattr(self, name), bool):
                raise ConfigError(f"{name} must be a boolean")
        for name in _FLOAT_FIELDS:
            val = getattr(self, name)
            if not isinstance(val, (int, float)) or isinstance(val, bool):
                raise ConfigError(f"{name} must be a number")
        if not isinstance(self.global_hotkey, str) or not self.global_hotkey.strip():
            raise ConfigError("global_hotkey must be a non-empty string")
        if self.camera_index < 0:
            raise ConfigError("camera_index must be >= 0")
        if self.frame_width <= 0 or self.frame_height <= 0:
            raise ConfigError("frame_width and frame_height must be > 0")
        if not 0.0 < self.detection_confidence <= 1.0:
            raise ConfigError("detection_confidence must be in (0, 1]")
        if not 0.0 < self.mouse_smoothing <= 1.0:
            raise ConfigError("mouse_smoothing must be in (0, 1]")
        if self.mouse_sensitivity <= 0.0:
            raise ConfigError("mouse_sensitivity must be > 0")
        if not 0.0 < self.pinch_threshold <= 1.0:
            raise ConfigError("pinch_threshold must be in (0, 1]")
        for name in ("stable_frames", "no_hand_release_frames", "process_every", "max_hands"):
            if getattr(self, name) < 1:
                raise ConfigError(f"{name} must be >= 1")
        if self.tap_cooldown_ms < 0 or self.drag_threshold_ms < 0:
            raise ConfigError("cooldown and drag thresholds must be >= 0")
        return self

    @classmethod
    def load(cls, path: Path | None = None) -> Settings:
        path = Path(path) if path else ROOT / "config" / "default.json"
        if not path.exists():
            return cls().validate()
        data = _read_json(path)
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ConfigError(f"Unknown setting(s): {', '.join(sorted(unknown))}")
        return cls(**data).validate()

    def save(self, path: Path | None = None) -> Path:
        """Validate and write settings as indented UTF-8 JSON."""
        self.validate()
        target = Path(path) if path else ROOT / "config" / "default.json"
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"Cannot write settings to {target}: {exc}") from exc
        return target


@dataclass(frozen=True)
class Binding:
    key: str
    mode: str = "hold"
    hand: str | None = None


def _valid_profile_gestures() -> set[str]:
    custom_dir = ROOT / "config" / "custom_gestures"
    custom_names = {p.stem for p in custom_dir.glob("*.json")} if custom_dir.exists() else set()
    return ({g.name for g in Gesture} - {"NONE"}) | custom_names


def _normalize_hand(raw_hand: object, gesture: str) -> str | None:
    if raw_hand is None:
        return None
    if not isinstance(raw_hand, str):
        raise ConfigError(f"Invalid hand '{raw_hand}' for {gesture}")
    norm = raw_hand.strip().lower()
    if norm not in VALID_HANDS:
        raise ConfigError(f"Invalid hand '{raw_hand}' for {gesture}")
    return None if norm == "any" else norm


def _parse_binding_spec(spec: object, gesture: str) -> Binding:
    if not isinstance(spec, dict):
        raise ConfigError(f"Binding for '{gesture}' must be a JSON object")
    mode = spec.get("mode", "hold")
    if mode not in VALID_MODES:
        raise ConfigError(f"Invalid mode '{mode}' for {gesture}")
    raw_key = spec.get("key")
    if not isinstance(raw_key, str) or not raw_key:
        raise ConfigError(f"Missing 'key' for {gesture}")
    norm_key = raw_key.lower()
    if norm_key not in VALID_KEYS:
        raise ConfigError(f"Unknown key '{raw_key}' for {gesture}")
    hand = _normalize_hand(spec.get("hand"), gesture)
    return Binding(norm_key, mode, hand)


@dataclass
class Profile:
    name: str
    bindings: dict[str, Binding]
    description: str = ""
    mode: str = "keyboard"
    _hand_bindings: dict[tuple[str, str | None], Binding] = field(
        default_factory=dict, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if not self._hand_bindings:
            for gesture, binding in self.bindings.items():
                self._hand_bindings[(gesture, binding.hand)] = binding

    @property
    def is_two_hand(self) -> bool:
        """True if any binding targets a specific hand ('left' or 'right')."""
        return any(hand is not None for _, hand in self._hand_bindings)

    def get_binding(self, gesture: str, hand: HandRole | str | None = None) -> Binding | None:
        """Resolve binding for (gesture, hand), preferring exact hand match over 'any'."""
        hand_key = hand.value if isinstance(hand, HandRole) else hand
        if hand_key is not None and (gesture, hand_key) in self._hand_bindings:
            return self._hand_bindings[(gesture, hand_key)]
        return self._hand_bindings.get((gesture, None))

    @classmethod
    def load(cls, path: Path) -> Profile:
        data = _read_json(Path(path))
        if "name" not in data or "bindings" not in data:
            raise ConfigError("Profile needs 'name' and 'bindings'")
        if not isinstance(data["name"], str) or not data["name"].strip():
            raise ConfigError("Profile 'name' must be a non-empty string")
        if not isinstance(data["bindings"], dict):
            raise ConfigError("Profile 'bindings' must be a JSON object")
        description = data.get("description", "")
        if not isinstance(description, str):
            raise ConfigError("Profile 'description' must be a string")
        profile_mode = data.get("mode", "keyboard")
        if not isinstance(profile_mode, str) or profile_mode not in VALID_PROFILE_MODES:
            raise ConfigError(f"Invalid profile mode '{profile_mode}'")
        valid_gestures = _valid_profile_gestures()
        bindings: dict[str, Binding] = {}
        hand_bindings: dict[tuple[str, str | None], Binding] = {}
        for gesture, raw_spec in data["bindings"].items():
            if gesture not in valid_gestures:
                raise ConfigError(f"Unknown gesture '{gesture}' in profile")
            specs = raw_spec if isinstance(raw_spec, list) else [raw_spec]
            if not specs:
                raise ConfigError(f"Binding list for '{gesture}' cannot be empty")
            for spec in specs:
                parsed = _parse_binding_spec(spec, gesture)
                if (gesture, parsed.hand) in hand_bindings:
                    raise ConfigError(f"Duplicate hand binding '{parsed.hand}' for {gesture}")
                hand_bindings[(gesture, parsed.hand)] = parsed
                bindings.setdefault(gesture, parsed)
        return cls(data["name"], bindings, description, mode=profile_mode, _hand_bindings=hand_bindings)

    def validate(self) -> Profile:
        """Validate profile name and all gesture bindings."""
        if not isinstance(self.name, str) or not self.name.strip():
            raise ConfigError("Profile 'name' must be a non-empty string")
        if self.mode not in VALID_PROFILE_MODES:
            raise ConfigError(f"Invalid profile mode '{self.mode}'")
        valid_gestures = _valid_profile_gestures()
        entries = list(self._hand_bindings.items()) if self._hand_bindings else [
            ((g, b.hand), b) for g, b in self.bindings.items()
        ]
        for (gesture, _hand), binding in entries:
            if gesture not in valid_gestures:
                raise ConfigError(f"Unknown gesture '{gesture}' in profile")
            if binding.mode not in VALID_MODES:
                raise ConfigError(f"Invalid mode '{binding.mode}' for {gesture}")
            if not binding.key or binding.key.lower() not in VALID_KEYS:
                raise ConfigError(f"Unknown key '{binding.key}' for {gesture}")
            if binding.hand not in (None, "left", "right"):
                raise ConfigError(f"Invalid hand '{binding.hand}' for {gesture}")
        return self

    def save(self, path: Path) -> Path:
        """Validate and write profile as indented UTF-8 JSON."""
        self.validate()
        grouped: dict[str, list[dict[str, str]]] = {}
        entries = self._hand_bindings.items() if self._hand_bindings else {
            (g, b.hand): b for g, b in self.bindings.items()
        }.items()
        for (gesture, _hand), b in entries:
            item: dict[str, str] = {"key": b.key.lower(), "mode": b.mode}
            if b.hand is not None:
                item["hand"] = b.hand
            grouped.setdefault(gesture, []).append(item)

        serialized_bindings: dict[str, object] = {
            g: items[0] if len(items) == 1 else items for g, items in grouped.items()
        }
        payload: dict[str, object] = {
            "name": self.name,
            "description": self.description,
            "bindings": serialized_bindings,
        }
        if self.mode != "keyboard":
            payload["mode"] = self.mode
        target = Path(path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"Cannot write profile to {target}: {exc}") from exc
        return target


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
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {path}: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"Expected JSON object in {path}")
    return data
