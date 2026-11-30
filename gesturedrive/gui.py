"""CustomTkinter Settings and Control GUI for GestureDrive.

Kept free of OpenCV/MediaPipe module-level imports.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from . import __version__
from .config import ConfigError, Profile, Settings, list_profiles, resolve_profile_path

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

    def __init__(self, root: Any | None = None) -> None:
        if ctk is None:
            raise RuntimeError("customtkinter is not installed. Run: pip install customtkinter")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.root = root if root is not None else ctk.CTk()
        self.root.title("GestureDrive")
        self.root.geometry("860x620")
        self.root.minsize(640, 440)
        self._appearance = "dark"
        self.selected_profile: Profile | None = None
        self.selected_profile_path: Path | None = None
        self.available_profiles: list[str] = []
        self.settings, self._settings_load_error = self._load_initial_settings()
        self._slider_widgets: dict[str, tuple[Any, Any, bool]] = {}
        self._entry_widgets: dict[str, Any] = {}
        self._switch_widgets: dict[str, Any] = {}
        self._build_layout()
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

        self.content = ctk.CTkFrame(self.root, corner_radius=8)
        self.content.grid(row=0, column=1, padx=12, pady=12, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)

        self.tabs = ctk.CTkTabview(self.content)
        self.tabs.grid(row=0, column=0, padx=8, pady=8, sticky="nsew")
        self.profile_tab = self.tabs.add("Profile & Bindings")
        self.settings_tab = self.tabs.add("Settings")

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
        self.bindings_frame.pack(padx=12, pady=(0, 12), fill="both", expand=True)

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
            self.profile_name_label.configure(text="No profiles found")
            self.profile_desc_label.configure(text="Add a .json profile inside the profiles/ directory.")
            self.profile_error_label.configure(text="")
            self._render_bindings([])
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

    def on_profile_selected(self, name: str) -> None:
        """Load the selected profile and refresh the bindings view."""
        if not name or name == "(none)":
            return
        try:
            path = resolve_profile_path(name)
            profile = Profile.load(path)
        except ConfigError as exc:
            self.selected_profile = None
            self.selected_profile_path = None
            self.profile_name_label.configure(text=f"Invalid profile: {name}")
            self.profile_desc_label.configure(text="")
            self.profile_error_label.configure(text=str(exc))
            self._render_bindings([])
            return

        self.selected_profile = profile
        self.selected_profile_path = path
        self.profile_name_label.configure(text=profile.name)
        self.profile_desc_label.configure(text=profile.description or "No description.")
        self.profile_error_label.configure(text="")
        self._render_bindings(format_bindings_summary(profile))

    def _render_bindings(self, lines: list[str]) -> None:
        for child in self.bindings_frame.winfo_children():
            child.destroy()
        for line in lines:
            lbl = ctk.CTkLabel(self.bindings_frame, text=line, anchor="w")
            lbl.pack(padx=8, pady=4, fill="x")

    def save_settings(self) -> bool:
        """Validate widget values and persist Settings to config/default.json."""
        try:
            validated = self.build_settings_from_widgets()
            target = validated.save()
        except ConfigError as exc:
            self.settings_status_label.configure(text=str(exc), text_color="#ff6b6b")
            return False
        self.settings = validated
        self._sync_widgets_from_settings()
        self.settings_status_label.configure(text=f"Saved settings to {target.name}", text_color="#4ecdc4")
        return True

    def reset_settings(self) -> None:
        """Restore factory default Settings and sync widgets."""
        self.settings = Settings()
        self._sync_widgets_from_settings()
        self.settings_status_label.configure(
            text="Restored defaults (click Save Settings to persist).",
            text_color="#f7b731",
        )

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
