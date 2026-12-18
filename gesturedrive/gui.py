"""CustomTkinter Settings and Control GUI for GestureDrive.

Kept free of OpenCV/MediaPipe module-level imports.
"""
from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from . import __version__
from .calibration import CalibrationProfile, CalibrationSession, default_calibration_path
from .config import (
    VALID_KEYS,
    Binding,
    ConfigError,
    Profile,
    Settings,
    list_profiles,
    resolve_profile_path,
)
from .gestures import Gesture
from .recorder import (
    CustomGestureMatcher,
    CustomGestureTemplate,
    GestureRecorder,
    list_custom_gestures,
)

log = logging.getLogger("gesturedrive")

try:
    import customtkinter as ctk
except ImportError:  # pragma: no cover
    ctk = None  # type: ignore[assignment]

_SLIDER_SPECS: tuple[tuple[str, str, float, float, int, bool], ...] = (
    ("detection_confidence", "Detection Confidence", 0.1, 1.0, 18, True),
    ("stable_frames", "Stable Frames", 1, 10, 9, False),
    ("no_hand_release_frames", "Hand-Loss Release Frames", 1, 20, 19, False),
    ("process_every", "Process Every N Frames", 1, 5, 4, False),
    ("tap_cooldown_ms", "Tap Cooldown (ms)", 0, 1000, 20, False),
)

_ENTRY_SPECS: tuple[tuple[str, str], ...] = (
    ("camera_index", "Camera Index"),
    ("frame_width", "Frame Width"),
    ("frame_height", "Frame Height"),
    ("max_hands", "Max Hands"),
)

_SWITCH_SPECS: tuple[tuple[str, str], ...] = (
    ("mirror", "Mirror Webcam"),
    ("flip_handedness", "Flip Handedness"),
    ("show_preview", "Show Preview Window"),
)

_TK_KEYSYM_MAP: dict[str, str] = {
    "return": "enter",
    "kp_enter": "enter",
    "escape": "esc",
    "prior": "pageup",
    "next": "pagedown",
    "control_l": "ctrlleft",
    "control_r": "ctrlright",
    "shift_l": "shiftleft",
    "shift_r": "shiftright",
    "alt_l": "altleft",
    "alt_r": "altright",
    "super_l": "winleft",
    "super_r": "winright",
    "plus": "+",
    "minus": "-",
    "equal": "=",
    "comma": ",",
    "period": ".",
    "slash": "/",
    "backslash": "\\",
    "semicolon": ";",
    "apostrophe": "'",
    "grave": "`",
    "bracketleft": "[",
    "bracketright": "]",
}


def keysym_to_pyautogui(keysym: str) -> str | None:
    """Translate a tkinter event keysym to a validated PyAutoGUI key name."""
    if not keysym:
        return None
    low = keysym.lower()
    mapped = _TK_KEYSYM_MAP.get(low, low)
    return mapped if mapped in VALID_KEYS else None


def find_duplicate_keys(bindings: dict[str, Binding]) -> list[str]:
    """Return sorted key names assigned to more than one gesture."""
    counts: dict[str, int] = {}
    for b in bindings.values():
        counts[b.key] = counts.get(b.key, 0) + 1
    return sorted(k for k, n in counts.items() if n > 1)


def format_bindings_summary(profile: Profile) -> list[str]:
    """Return human-readable lines summarizing a profile's gesture bindings."""
    if not profile.bindings:
        return ["(no bindings configured)"]
    return [f"{gesture} -> {binding.key} ({binding.mode})" for gesture, binding in profile.bindings.items()]


def _parse_int_text(raw: str, field_name: str) -> int:
    text = raw.strip()
    if not text:
        raise ConfigError(f"{field_name} cannot be empty")
    try:
        return int(text)
    except ValueError as exc:
        raise ConfigError(f"{field_name} must be an integer (got {raw!r})") from exc


class GestureDriveGUI:
    """Main desktop control panel for GestureDrive."""

    def __init__(
        self,
        root: Any | None = None,
        session_runner: Callable[..., int] | None = None,
        confirm_handler: Callable[[str, str], bool] | None = None,
        error_handler: Callable[[str, str], None] | None = None,
    ) -> None:
        if ctk is None:
            raise RuntimeError("customtkinter is not installed. Run: pip install customtkinter")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.root = root if root is not None else ctk.CTk()
        self.root.title("GestureDrive")
        self.root.geometry("860x620")
        self.root.minsize(640, 440)
        self._appearance = "dark"
        self._session_runner = session_runner
        self._confirm_handler = confirm_handler
        self._error_handler = error_handler
        self._stop_event: threading.Event | None = None
        self._pause_event: threading.Event | None = None
        self._engine_thread: threading.Thread | None = None
        self._status_queue: queue.Queue[dict[str, Any]] = queue.Queue()
        self._polling = False
        self.selected_profile: Profile | None = None
        self.selected_profile_path: Path | None = None
        self.available_profiles: list[str] = []
        self._draft_bindings: dict[str, Binding] = {}
        self._bindings_dirty = False
        self.settings, self._settings_load_error = self._load_initial_settings()
        self._slider_widgets: dict[str, tuple[Any, Any, bool]] = {}
        self._entry_widgets: dict[str, Any] = {}
        self._switch_widgets: dict[str, Any] = {}
        self._build_layout()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._sync_widgets_from_settings()
        if self._settings_load_error:
            self.settings_status_label.configure(
                text=f"Config load error (using defaults): {self._settings_load_error}",
                text_color="#ff6b6b",
            )
        self.refresh_profiles()

    @staticmethod
    def _load_initial_settings() -> tuple[Settings, str | None]:
        try:
            return Settings.load(), None
        except ConfigError as exc:
            return Settings(), str(exc)

    def _build_layout(self) -> None:
        self.root.grid_columnconfigure(0, weight=0, minsize=230)
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=0)

        self.sidebar = ctk.CTkFrame(self.root, width=230, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.title_label = ctk.CTkLabel(
            self.sidebar,
            text="GestureDrive",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        self.title_label.pack(padx=16, pady=(18, 12), anchor="w")

        self.profile_label = ctk.CTkLabel(self.sidebar, text="Profile", anchor="w")
        self.profile_label.pack(padx=16, pady=(4, 2), anchor="w")

        self.profile_combo = ctk.CTkComboBox(
            self.sidebar,
            values=[],
            command=self.on_profile_selected,
            state="readonly",
        )
        self.profile_combo.pack(padx=16, pady=(0, 6), fill="x")

        self.refresh_btn = ctk.CTkButton(
            self.sidebar,
            text="Refresh Profiles",
            command=self.refresh_profiles,
            height=28,
        )
        self.refresh_btn.pack(padx=16, pady=(0, 12), fill="x")

        self.dry_run_switch = ctk.CTkSwitch(self.sidebar, text="Dry Run (no keys)")
        self.dry_run_switch.pack(padx=16, pady=(4, 12), anchor="w")

        self.start_btn = ctk.CTkButton(
            self.sidebar,
            text="Start",
            fg_color="#2e7d32",
            hover_color="#1b5e20",
            command=self.start_engine,
        )
        self.start_btn.pack(padx=16, pady=(0, 6), fill="x")

        self.pause_btn = ctk.CTkButton(
            self.sidebar,
            text="Pause / Resume",
            state="disabled",
            command=self.toggle_pause,
        )
        self.pause_btn.pack(padx=16, pady=(0, 6), fill="x")

        self.stop_btn = ctk.CTkButton(
            self.sidebar,
            text="Stop",
            fg_color="#c62828",
            hover_color="#8e0000",
            state="disabled",
            command=self.stop_engine,
        )
        self.stop_btn.pack(padx=16, pady=(0, 12), fill="x")

        self.calibrate_btn = ctk.CTkButton(
            self.sidebar,
            text="Calibrate...",
            command=self.open_calibration_wizard,
        )
        self.calibrate_btn.pack(padx=16, pady=(4, 6), fill="x")

        self.reset_cal_btn = ctk.CTkButton(
            self.sidebar,
            text="Reset Calibration",
            command=self.reset_calibration,
        )
        self.reset_cal_btn.pack(padx=16, pady=(0, 12), fill="x")

        self.content = ctk.CTkFrame(self.root, corner_radius=8)
        self.content.grid(row=0, column=1, padx=12, pady=12, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.tabs = ctk.CTkTabview(self.content)
        self.tabs.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")
        self.profile_tab = self.tabs.add("Profile & Bindings")
        self.settings_tab = self.tabs.add("Settings")
        self.custom_tab = self.tabs.add("Custom Gestures")

        self.profile_name_label = ctk.CTkLabel(
            self.profile_tab,
            text="No profile loaded",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        )
        self.profile_name_label.pack(padx=12, pady=(10, 4), fill="x")

        self.profile_desc_label = ctk.CTkLabel(
            self.profile_tab,
            text="",
            anchor="w",
            justify="left",
            wraplength=540,
        )
        self.profile_desc_label.pack(padx=12, pady=(0, 8), fill="x")

        self.profile_error_label = ctk.CTkLabel(
            self.profile_tab,
            text="",
            text_color="#ff6b6b",
            anchor="w",
            wraplength=540,
        )
        self.profile_error_label.pack(padx=12, pady=(0, 8), fill="x")

        self.bindings_frame = ctk.CTkScrollableFrame(self.profile_tab)
        self.bindings_frame.pack(padx=12, pady=(0, 8), fill="both", expand=True)

        self.profile_actions = ctk.CTkFrame(self.profile_tab, fg_color="transparent")
        self.profile_actions.pack(padx=12, pady=(0, 10), fill="x")

        self.save_profile_btn = ctk.CTkButton(
            self.profile_actions,
            text="Save Profile",
            command=self.save_profile,
        )
        self.save_profile_btn.pack(side="left", padx=(0, 8))

        self.revert_profile_btn = ctk.CTkButton(
            self.profile_actions,
            text="Revert",
            command=self.revert_profile,
        )
        self.revert_profile_btn.pack(side="left")

        self.settings_scroll = ctk.CTkScrollableFrame(self.settings_tab)
        self.settings_scroll.pack(padx=12, pady=(8, 8), fill="both", expand=True)
        self._build_settings_controls()

        self.settings_status_label = ctk.CTkLabel(
            self.settings_tab,
            text="",
            anchor="w",
            wraplength=540,
        )
        self.settings_status_label.pack(padx=12, pady=(0, 6), fill="x")

        self.settings_actions = ctk.CTkFrame(self.settings_tab, fg_color="transparent")
        self.settings_actions.pack(padx=12, pady=(0, 10), fill="x")

        self.save_settings_btn = ctk.CTkButton(
            self.settings_actions,
            text="Save Settings",
            command=self.save_settings,
        )
        self.save_settings_btn.pack(side="left", padx=(0, 8))

        self.reset_settings_btn = ctk.CTkButton(
            self.settings_actions,
            text="Reset Defaults",
            command=self.reset_settings,
        )
        self.reset_settings_btn.pack(side="left")

        self._build_custom_gestures_tab()

        self.status_bar = ctk.CTkFrame(self.root, height=32, corner_radius=0)
        self.status_bar.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.version_label = ctk.CTkLabel(self.status_bar, text=f"v{__version__}")
        self.version_label.pack(side="left", padx=12, pady=4)

        self.status_label = ctk.CTkLabel(self.status_bar, text="Stopped")
        self.status_label.pack(side="right", padx=12, pady=4)

    def _build_settings_controls(self) -> None:
        for field_name, label_text in _ENTRY_SPECS:
            row = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=4)
            ctk.CTkLabel(row, text=label_text, width=190, anchor="w").pack(side="left")
            entry = ctk.CTkEntry(row, width=120)
            entry.pack(side="right")
            self._entry_widgets[field_name] = entry

        for field_name, label_text, lo, hi, steps, is_float in _SLIDER_SPECS:
            row = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=4)
            ctk.CTkLabel(row, text=label_text, width=190, anchor="w").pack(side="left")
            val_lbl = ctk.CTkLabel(row, text="", width=52, anchor="e")
            val_lbl.pack(side="right")

            def _make_cb(lbl: Any, flt: bool):
                return lambda v: lbl.configure(text=f"{float(v):.2f}" if flt else str(round(float(v))))

            slider = ctk.CTkSlider(
                row,
                from_=lo,
                to=hi,
                number_of_steps=steps,
                command=_make_cb(val_lbl, is_float),
            )
            slider.pack(side="right", fill="x", expand=True, padx=(8, 8))
            self._slider_widgets[field_name] = (slider, val_lbl, is_float)

        for field_name, label_text in _SWITCH_SPECS:
            row = ctk.CTkFrame(self.settings_scroll, fg_color="transparent")
            row.pack(fill="x", padx=8, pady=4)
            switch = ctk.CTkSwitch(row, text=label_text)
            switch.pack(side="left")
            self._switch_widgets[field_name] = switch

    def _sync_widgets_from_settings(self) -> None:
        for field_name, entry in self._entry_widgets.items():
            entry.delete(0, "end")
            entry.insert(0, str(getattr(self.settings, field_name)))

        for field_name, (slider, val_lbl, is_float) in self._slider_widgets.items():
            raw_val = getattr(self.settings, field_name)
            slider.set(float(raw_val))
            val_lbl.configure(text=f"{float(raw_val):.2f}" if is_float else str(int(raw_val)))

        for field_name, switch in self._switch_widgets.items():
            if getattr(self.settings, field_name):
                switch.select()
            else:
                switch.deselect()

    def build_settings_from_widgets(self) -> Settings:
        """Read all 12 settings controls and return a validated Settings instance."""
        kwargs: dict[str, Any] = {}
        for field_name, entry in self._entry_widgets.items():
            kwargs[field_name] = _parse_int_text(str(entry.get()), field_name)

        for field_name, (slider, _lbl, is_float) in self._slider_widgets.items():
            val = float(slider.get())
            kwargs[field_name] = round(val, 2) if is_float else round(val)

        for field_name, switch in self._switch_widgets.items():
            kwargs[field_name] = bool(switch.get())

        kwargs["global_hotkey"] = self.settings.global_hotkey
        kwargs["mouse_smoothing"] = self.settings.mouse_smoothing
        kwargs["mouse_sensitivity"] = self.settings.mouse_sensitivity
        kwargs["pinch_threshold"] = self.settings.pinch_threshold
        kwargs["drag_threshold_ms"] = self.settings.drag_threshold_ms
        return Settings(**kwargs).validate()

    def refresh_profiles(self) -> None:
        """Reload the profile dropdown from disk."""
        profiles = list_profiles()
        self.available_profiles = profiles
        if not profiles:
            self.profile_combo.configure(values=["(none)"])
            self.profile_combo.set("(none)")
            self.selected_profile = None
            self.selected_profile_path = None
            self._draft_bindings = {}
            self._bindings_dirty = False
            self.profile_name_label.configure(text="No profiles found")
            self.profile_desc_label.configure(text="Add a .json profile inside the profiles/ directory.")
            self.profile_error_label.configure(text="")
            self._render_bindings_editor()
            return

        self.profile_combo.configure(values=profiles)
        current = self.profile_combo.get()
        if current in profiles:
            target = current
        elif "hill_climb_racing" in profiles:
            target = "hill_climb_racing"
        else:
            target = profiles[0]
        self.profile_combo.set(target)
        self.on_profile_selected(target)

    def on_profile_selected(self, name: str, force: bool = False) -> None:
        """Load the selected profile and refresh the bindings view."""
        if not name or name == "(none)":
            return
        if (
            not force
            and self._bindings_dirty
            and self.selected_profile_path is not None
            and name != self.selected_profile_path.stem
            and not self._confirm(
                "Unsaved Changes",
                f"Discard unsaved binding edits in '{self.selected_profile_path.stem}'?",
            )
        ):
            self.profile_combo.set(self.selected_profile_path.stem)
            return
        try:
            path = resolve_profile_path(name)
            profile = Profile.load(path)
        except ConfigError as exc:
            log.error("Failed to load profile '%s': %s", name, exc)
            self.selected_profile = None
            self.selected_profile_path = None
            self._draft_bindings = {}
            self._bindings_dirty = False
            self.profile_name_label.configure(text=f"Invalid profile: {name}")
            self.profile_desc_label.configure(text="")
            self.profile_error_label.configure(text=str(exc), text_color="#ff6b6b")
            self._render_bindings_editor()
            return

        self.selected_profile = profile
        self.selected_profile_path = path
        self._draft_bindings = dict(profile.bindings)
        self._bindings_dirty = False
        self.profile_name_label.configure(text=profile.name)
        self.profile_desc_label.configure(text=profile.description or "No description.")
        self._update_duplicate_warning()
        self._render_bindings_editor()

    def _update_duplicate_warning(self) -> None:
        dups = find_duplicate_keys(self._draft_bindings)
        if dups:
            self.profile_error_label.configure(
                text=f"Warning: duplicate key assignment ({', '.join(dups)})",
                text_color="#f7b731",
            )
        else:
            self.profile_error_label.configure(text="", text_color="#ff6b6b")

    def _render_bindings_editor(self) -> None:
        for child in self.bindings_frame.winfo_children():
            child.destroy()
        if self.selected_profile is None:
            return
        gesture_names = [g.name for g in Gesture if g != Gesture.NONE] + [
            name for name in list_custom_gestures() if name not in {g.name for g in Gesture}
        ]
        for gname in gesture_names:
            binding = self._draft_bindings.get(gname)
            row = ctk.CTkFrame(self.bindings_frame, fg_color="transparent")
            row.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(row, text=gname, width=120, anchor="w").pack(side="left")
            key_text = binding.key if binding else "(unbound)"
            ctk.CTkLabel(row, text=key_text, width=90, anchor="w").pack(side="left", padx=6)

            if binding is not None:
                seg = ctk.CTkSegmentedButton(
                    row,
                    values=["hold", "tap"],
                    command=lambda mode, gn=gname: self.set_binding_mode(gn, mode),
                    width=110,
                )
                seg.set(binding.mode)
                seg.pack(side="left", padx=6)

            ctk.CTkButton(
                row,
                text="Edit" if binding else "Assign",
                width=70,
                command=lambda gn=gname: self._open_key_capture(gn),
            ).pack(side="right", padx=(4, 0))
            if binding is not None:
                ctk.CTkButton(
                    row,
                    text="Clear",
                    width=64,
                    command=lambda gn=gname: self.clear_binding(gn),
                ).pack(side="right")

    def set_binding_key(self, gesture_name: str, key: str) -> None:
        """Assign or update the key for a gesture in the draft profile."""
        norm = key.strip().lower()
        if norm not in VALID_KEYS:
            raise ConfigError(f"Unsupported key: {key!r}")
        existing = self._draft_bindings.get(gesture_name)
        mode = existing.mode if existing else "hold"
        self._draft_bindings[gesture_name] = Binding(norm, mode)
        self._bindings_dirty = True
        self._update_duplicate_warning()
        self._render_bindings_editor()

    def set_binding_mode(self, gesture_name: str, mode: str) -> None:
        """Update hold/tap mode for a bound gesture in the draft profile."""
        existing = self._draft_bindings.get(gesture_name)
        if existing is None:
            return
        self._draft_bindings[gesture_name] = Binding(existing.key, mode)
        self._bindings_dirty = True

    def clear_binding(self, gesture_name: str) -> None:
        """Remove a gesture binding from the draft profile."""
        if gesture_name in self._draft_bindings:
            del self._draft_bindings[gesture_name]
            self._bindings_dirty = True
            self._update_duplicate_warning()
            self._render_bindings_editor()

    def save_profile(self) -> bool:
        """Validate and save edited bindings back to the active profile JSON."""
        if self.selected_profile is None or self.selected_profile_path is None:
            return False
        if self.selected_profile_path.exists() and not self._confirm(
            "Overwrite Profile",
            f"Save changes to '{self.selected_profile_path.name}'?",
        ):
            return False
        updated = Profile(
            name=self.selected_profile.name,
            bindings=dict(self._draft_bindings),
            description=self.selected_profile.description,
            mode=self.selected_profile.mode,
        )
        try:
            updated.save(self.selected_profile_path)
        except ConfigError as exc:
            log.error("Failed to save profile: %s", exc)
            self.profile_error_label.configure(text=str(exc), text_color="#ff6b6b")
            self._show_error("Profile Save Error", str(exc))
            return False
        self.selected_profile = updated
        self._bindings_dirty = False
        self.profile_error_label.configure(
            text=f"Saved profile to {self.selected_profile_path.name}",
            text_color="#4ecdc4",
        )
        return True

    def revert_profile(self) -> None:
        """Discard unsaved edits and reload the active profile from disk."""
        if self.selected_profile_path is None:
            return
        self.on_profile_selected(self.selected_profile_path.stem, force=True)

    def _open_key_capture(self, gesture_name: str) -> None:
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(f"Bind {gesture_name}")
        dialog.geometry("320x140")
        dialog.grab_set()
        ctk.CTkLabel(dialog, text=f"Press any key for {gesture_name}...").pack(pady=(24, 8))
        err_lbl = ctk.CTkLabel(dialog, text="", text_color="#ff6b6b")
        err_lbl.pack(pady=(0, 8))

        def _on_key(event: Any) -> None:
            mapped = keysym_to_pyautogui(getattr(event, "keysym", ""))
            if mapped is None:
                err_lbl.configure(text=f"Unsupported key: {getattr(event, 'keysym', '')}")
                return
            self.set_binding_key(gesture_name, mapped)
            dialog.destroy()

        dialog.bind("<KeyPress>", _on_key)
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)

    def save_settings(self) -> bool:
        """Validate widget values and persist Settings to config/default.json."""
        self.save_settings_btn.configure(state="disabled")
        try:
            validated = self.build_settings_from_widgets()
            target = validated.save()
        except ConfigError as exc:
            log.error("Failed to save settings: %s", exc)
            self.settings_status_label.configure(text=str(exc), text_color="#ff6b6b")
            self._show_error("Invalid Settings", str(exc))
            return False
        finally:
            self.save_settings_btn.configure(state="normal")
        self.settings = validated
        self._sync_widgets_from_settings()
        self.settings_status_label.configure(text=f"Saved settings to {target.name}", text_color="#4ecdc4")
        return True

    def reset_settings(self) -> bool:
        """Restore factory default Settings and sync widgets after confirmation."""
        if not self._confirm("Reset Settings", "Reset all settings to factory defaults?"):
            return False
        self.settings = Settings()
        self._sync_widgets_from_settings()
        self.settings_status_label.configure(
            text="Restored defaults (click Save Settings to persist).",
            text_color="#f7b731",
        )
        return True

    def start_engine(self) -> bool:
        """Validate configuration and start gesture recognition on a background thread."""
        if self.is_running:
            return False
        if self.selected_profile is None:
            msg = "Select a valid profile before starting."
            self.status_label.configure(text=f"Error: {msg}")
            self._show_error("Profile Required", msg)
            return False
        try:
            settings = self.build_settings_from_widgets()
            profile = Profile(
                name=self.selected_profile.name,
                bindings=dict(self._draft_bindings),
                description=self.selected_profile.description,
                mode=self.selected_profile.mode,
            ).validate()
        except ConfigError as exc:
            log.error("Cannot start engine due to invalid config: %s", exc)
            self.status_label.configure(text=f"Config error: {exc}")
            self._show_error("Invalid Configuration", str(exc))
            return False

        from .controller import DryRunBackend, PyAutoGUIBackend

        dry_run = bool(self.dry_run_switch.get())
        backend = DryRunBackend() if dry_run else PyAutoGUIBackend()
        runner = self._session_runner
        if runner is None:
            from .app import run_session

            runner = run_session

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self.settings = settings
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.pause_btn.configure(state="normal")
        self.status_label.configure(text="Running...")

        cal_profile: CalibrationProfile | None = None
        cal_path = default_calibration_path()
        if cal_path.exists():
            try:
                cal_profile = CalibrationProfile.load(cal_path)
            except ConfigError as exc:
                log.warning("Ignoring invalid calibration file %s: %s", cal_path, exc)

        def _worker() -> None:
            rc = 0
            err: str | None = None
            try:
                rc = runner(
                    settings,
                    profile,
                    backend,
                    stop_event=self._stop_event,
                    pause_event=self._pause_event,
                    on_status=self._status_queue.put,
                    dry_run=dry_run,
                    calibration_profile=cal_profile,
                )
            except Exception as exc:  # pragma: no cover - surfaced in GUI-007
                log.exception("Engine thread failed")
                rc = 1
                err = str(exc)
            self._status_queue.put({"stopped": True, "rc": rc, "error": err})

        self._engine_thread = threading.Thread(target=_worker, daemon=True)
        self._engine_thread.start()
        if not self._polling:
            self._polling = True
            self.root.after(100, self._poll_status)
        return True

    @property
    def is_running(self) -> bool:
        return self._engine_thread is not None and self._engine_thread.is_alive()

    def toggle_pause(self) -> bool:
        """Toggle pause state while engine is running."""
        if not self.is_running or self._pause_event is None:
            return False
        if self._pause_event.is_set():
            self._pause_event.clear()
            self.status_label.configure(text="Running...")
            return False
        self._pause_event.set()
        self.status_label.configure(text="Paused")
        return True

    def stop_engine(self) -> None:
        """Signal the engine worker to stop and wait cleanly for key release."""
        if self._stop_event is not None:
            self._stop_event.set()
        if self._engine_thread is not None and self._engine_thread.is_alive():
            self._engine_thread.join(timeout=2.0)
        self._set_stopped_ui("Stopped")

    def _set_stopped_ui(self, label_text: str) -> None:
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.pause_btn.configure(state="disabled")
        self.status_label.configure(text=label_text)

    def _poll_status(self) -> None:
        stopped_msg: dict[str, Any] | None = None
        while True:
            try:
                msg = self._status_queue.get_nowait()
            except queue.Empty:
                break
            if msg.get("stopped"):
                stopped_msg = msg
            elif msg.get("paused"):
                self.status_label.configure(text="Paused")
            else:
                fps = float(msg.get("fps", 0.0))
                gesture = msg.get("gesture", "NONE")
                self.status_label.configure(text=f"Running ({fps:.1f} FPS) - {gesture}")

        if stopped_msg is not None:
            self._polling = False
            rc = stopped_msg.get("rc", 0)
            err = stopped_msg.get("error")
            if err:
                self._set_stopped_ui(f"Error: {err}")
                self._show_error("Engine Error", str(err))
            elif rc != 0:
                cam_msg = (
                    f"Cannot open camera {self.settings.camera_index}. "
                    "Try another Camera Index in Settings or close other apps using the webcam."
                )
                self._set_stopped_ui("Camera error (stopped)")
                self._show_error("Camera Unavailable", cam_msg)
            else:
                self._set_stopped_ui("Stopped")
            return

        if self.is_running:
            self.root.after(100, self._poll_status)
        else:
            self._polling = False

    def _show_error(self, title: str, message: str) -> None:
        if self._error_handler is not None:
            self._error_handler(title, message)
            return
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(title)
        dialog.geometry("380x160")
        dialog.grab_set()
        ctk.CTkLabel(dialog, text=message, wraplength=340, justify="left").pack(
            padx=16, pady=(20, 12), fill="both", expand=True
        )
        ctk.CTkButton(dialog, text="OK", width=90, command=dialog.destroy).pack(pady=(0, 14))

    def _confirm(self, title: str, message: str) -> bool:
        if self._confirm_handler is not None:
            return bool(self._confirm_handler(title, message))
        result = {"ok": False}
        dialog = ctk.CTkToplevel(self.root)
        dialog.title(title)
        dialog.geometry("380x160")
        dialog.grab_set()
        ctk.CTkLabel(dialog, text=message, wraplength=340, justify="left").pack(
            padx=16, pady=(20, 12), fill="both", expand=True
        )
        btns = ctk.CTkFrame(dialog, fg_color="transparent")
        btns.pack(pady=(0, 14))

        def _accept() -> None:
            result["ok"] = True
            dialog.destroy()

        ctk.CTkButton(btns, text="Yes", width=90, command=_accept).pack(side="left", padx=6)
        ctk.CTkButton(btns, text="Cancel", width=90, command=dialog.destroy).pack(side="left", padx=6)
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        if hasattr(self.root, "wait_window"):
            self.root.wait_window(dialog)
        return result["ok"]

    def on_close(self) -> None:
        """Ensure background engine stops and keys are released on window close."""
        self.stop_engine()
        self.root.destroy()

    def open_calibration_wizard(self, samples_per_gesture: int = 30) -> Any:
        """Open the step-by-step gesture calibration wizard dialog."""
        session = CalibrationSession(samples_per_gesture=samples_per_gesture)
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Gesture Calibration Wizard")
        dialog.geometry("420x240")
        dialog.grab_set()

        prompt_lbl = ctk.CTkLabel(
            dialog,
            text=f"Show gesture: {session.current_gesture.name if session.current_gesture else 'DONE'}",
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        prompt_lbl.pack(pady=(20, 8))

        progress = ctk.CTkProgressBar(dialog, width=340)
        progress.set(0.0)
        progress.pack(pady=8)

        info_lbl = ctk.CTkLabel(dialog, text=f"0 / {samples_per_gesture} samples")
        info_lbl.pack(pady=4)

        btns = ctk.CTkFrame(dialog, fg_color="transparent")
        btns.pack(pady=14)
        save_btn = ctk.CTkButton(btns, text="Save", state="disabled", command=lambda: None)
        save_btn.pack(side="left", padx=6)
        ctk.CTkButton(btns, text="Cancel", command=dialog.destroy).pack(side="left", padx=6)

        def _feed_sample(lm_list: Any) -> bool:
            accepted = session.add_sample(lm_list)
            progress.set(session.overall_progress)
            if session.is_complete:
                prompt_lbl.configure(text="Calibration Complete!")
                info_lbl.configure(text="Click Save to store personalized thresholds.")
                save_btn.configure(state="normal")
            elif session.current_gesture is not None:
                prompt_lbl.configure(text=f"Show gesture: {session.current_gesture.name}")
                info_lbl.configure(text=f"{session.current_count} / {samples_per_gesture} samples")
            return accepted

        def _save_and_close() -> None:
            try:
                cal = session.build_profile()
                target = cal.save()
                self.status_label.configure(text=f"Calibration saved ({target.name})")
            except (ConfigError, ValueError) as exc:
                self._show_error("Calibration Error", str(exc))
            finally:
                dialog.destroy()

        save_btn.configure(command=_save_and_close)
        dialog._feed_sample = _feed_sample
        dialog._save_and_close = _save_and_close
        dialog._session = session
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        return dialog

    def reset_calibration(self) -> bool:
        """Delete saved calibration file after user confirmation."""
        target = default_calibration_path()
        if not target.exists():
            self.status_label.configure(text="No saved calibration to reset")
            return False
        if not self._confirm("Reset Calibration", "Delete personalized gesture calibration data?"):
            return False
        try:
            target.unlink()
            self.status_label.configure(text="Calibration reset to defaults")
            return True
        except OSError as exc:
            self._show_error("Calibration Error", str(exc))
            return False

    def _build_custom_gestures_tab(self) -> None:
        top = ctk.CTkFrame(self.custom_tab, fg_color="transparent")
        top.pack(padx=12, pady=(10, 6), fill="x")
        ctk.CTkLabel(
            top,
            text="Recorded Custom Gestures",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(side="left")
        ctk.CTkButton(top, text="Record New", command=self.open_record_gesture_dialog, width=110).pack(
            side="right"
        )
        self.custom_status_label = ctk.CTkLabel(self.custom_tab, text="", anchor="w", wraplength=540)
        self.custom_status_label.pack(padx=12, pady=(0, 6), fill="x")
        self.custom_list_frame = ctk.CTkScrollableFrame(self.custom_tab)
        self.custom_list_frame.pack(padx=12, pady=(0, 12), fill="both", expand=True)
        self.refresh_custom_gestures()

    def refresh_custom_gestures(self) -> list[str]:
        """Reload the Custom Gestures list from config/custom_gestures/."""
        for child in self.custom_list_frame.winfo_children():
            child.destroy()
        names = list_custom_gestures()
        if not names:
            ctk.CTkLabel(
                self.custom_list_frame,
                text="No custom gestures recorded yet.",
                anchor="w",
            ).pack(padx=8, pady=6, fill="x")
            return []
        for name in names:
            row = ctk.CTkFrame(self.custom_list_frame, fg_color="transparent")
            row.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(row, text=name, anchor="w").pack(side="left", padx=4)
            ctk.CTkButton(
                row,
                text="Delete",
                width=72,
                fg_color="#c62828",
                command=lambda n=name: self.delete_custom_gesture(n),
            ).pack(side="right", padx=(4, 0))
            ctk.CTkButton(
                row,
                text="Test",
                width=64,
                command=lambda n=name: self.test_custom_gesture_match(n, []),
            ).pack(side="right")
        return names

    def delete_custom_gesture(self, name: str) -> bool:
        """Confirm and delete a custom gesture template."""
        extra = " (currently used in active profile!)" if name in self._draft_bindings else ""
        if not self._confirm("Delete Custom Gesture", f"Delete custom gesture '{name}'?{extra}"):
            return False
        try:
            removed = CustomGestureTemplate.delete(name)
        except ConfigError as exc:
            self._show_error("Delete Error", str(exc))
            return False
        if removed:
            self.custom_status_label.configure(text=f"Deleted '{name}'", text_color="#4ecdc4")
            self.refresh_custom_gestures()
            self._render_bindings_editor()
        return removed

    def test_custom_gesture_match(self, name: str, lm_list: Any) -> tuple[str | None, float]:
        """Score a live landmark frame against saved custom gesture templates."""
        matcher = CustomGestureMatcher.from_directory()
        matched, dist = matcher.match(lm_list)
        if matched == name:
            self.custom_status_label.configure(
                text=f"Matched '{name}' (dist={dist:.3f})", text_color="#4ecdc4"
            )
        else:
            self.custom_status_label.configure(
                text=f"No match for '{name}' (best={matched or 'NONE'}, dist={dist:.3f})",
                text_color="#f7b731",
            )
        return matched, dist

    def open_record_gesture_dialog(self) -> Any:
        """Open the custom gesture recording dialog."""
        recorder = GestureRecorder()
        dialog = ctk.CTkToplevel(self.root)
        dialog.title("Record Custom Gesture")
        dialog.geometry("380x240")
        dialog.grab_set()

        name_entry = ctk.CTkEntry(dialog, placeholder_text="Gesture name (e.g. wave)")
        name_entry.pack(padx=16, pady=(18, 8), fill="x")

        kind_seg = ctk.CTkSegmentedButton(dialog, values=["static", "dynamic"])
        kind_seg.set("dynamic")
        kind_seg.pack(padx=16, pady=6)

        state_lbl = ctk.CTkLabel(dialog, text="Enter a name and start recording.")
        state_lbl.pack(pady=6)

        def _start() -> None:
            try:
                recorder.start(str(name_entry.get()), kind=str(kind_seg.get()))
                state_lbl.configure(text=f"Recording '{recorder.name}'...")
            except (ConfigError, ValueError) as exc:
                self._show_error("Invalid Gesture", str(exc))

        def _feed_frame(lm_list: Any) -> bool:
            ok = recorder.add_frame(lm_list)
            if recorder.state == "complete":
                state_lbl.configure(text="Recording complete! Click Save.")
            return ok

        def _save_and_close() -> None:
            try:
                tpl = recorder.finalize()
                tpl.save()
                self.custom_status_label.configure(
                    text=f"Saved custom gesture '{tpl.name}'", text_color="#4ecdc4"
                )
                self.refresh_custom_gestures()
                self._render_bindings_editor()
                dialog.destroy()
            except (ConfigError, ValueError) as exc:
                self._show_error("Recording Error", str(exc))

        btns = ctk.CTkFrame(dialog, fg_color="transparent")
        btns.pack(pady=10)
        ctk.CTkButton(btns, text="Start", width=80, command=_start).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Save", width=80, command=_save_and_close).pack(side="left", padx=4)
        ctk.CTkButton(btns, text="Cancel", width=80, command=dialog.destroy).pack(side="left", padx=4)

        dialog._recorder = recorder
        dialog._name_entry = name_entry
        dialog._kind_seg = kind_seg
        dialog._start = _start
        dialog._feed_frame = _feed_frame
        dialog._save_and_close = _save_and_close
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        return dialog

    def toggle_appearance(self) -> str:
        """Toggle between dark and light appearance modes."""
        self._appearance = "light" if self._appearance == "dark" else "dark"
        if ctk is not None:
            ctk.set_appearance_mode(self._appearance)
        return self._appearance

    def mainloop(self) -> None:
        """Start the CustomTkinter event loop."""
        self.root.mainloop()


def launch_gui() -> int:
    """Launch the GestureDrive Settings GUI."""
    if ctk is None:
        log.error("GUI requires customtkinter. Install with: pip install customtkinter")
        return 1
    app = GestureDriveGUI()
    app.mainloop()
    return 0
