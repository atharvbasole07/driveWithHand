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


def format_bindings_summary(profile: Profile) -> list[str]:
    """Return human-readable lines summarizing a profile's gesture bindings."""
    if not profile.bindings:
        return ["(no bindings configured)"]
    return [f"{gesture} -> {binding.key} ({binding.mode})" for gesture, binding in profile.bindings.items()]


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
        self._build_layout()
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
        """Validate and persist current Settings to config/default.json."""
        try:
            target = self.settings.save()
        except ConfigError as exc:
            self.settings_status_label.configure(text=str(exc), text_color="#ff6b6b")
            return False
        self.settings_status_label.configure(text=f"Saved settings to {target.name}", text_color="#4ecdc4")
        return True

    def reset_settings(self) -> None:
        """Restore factory default Settings in memory."""
        self.settings = Settings()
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
