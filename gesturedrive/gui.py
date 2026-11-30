"""CustomTkinter Settings and Control GUI for GestureDrive.

Kept free of OpenCV/MediaPipe module-level imports.
"""
from __future__ import annotations

import logging
from typing import Any

from . import __version__

log = logging.getLogger("gesturedrive")

try:
    import customtkinter as ctk
except ImportError:  # pragma: no cover
    ctk = None  # type: ignore[assignment]

_BaseWindow: type[Any] = ctk.CTk if ctk is not None else object


class GestureDriveGUI(_BaseWindow):  # type: ignore[misc]
    """Main desktop control panel for GestureDrive."""

    def __init__(self) -> None:
        if ctk is None:
            raise RuntimeError("customtkinter is not installed. Run: pip install customtkinter")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__()
        self.title("GestureDrive")
        self.geometry("860x620")
        self.minsize(640, 440)
        self._appearance = "dark"
        self._build_layout()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=0, minsize=220)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        self.title_label = ctk.CTkLabel(
            self.sidebar,
            text="GestureDrive",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        self.title_label.pack(padx=16, pady=(18, 12), anchor="w")

        self.content = ctk.CTkFrame(self, corner_radius=8)
        self.content.grid(row=0, column=1, padx=12, pady=12, sticky="nsew")

        self.status_bar = ctk.CTkFrame(self, height=32, corner_radius=0)
        self.status_bar.grid(row=1, column=0, columnspan=2, sticky="ew")

        self.version_label = ctk.CTkLabel(self.status_bar, text=f"v{__version__}")
        self.version_label.pack(side="left", padx=12, pady=4)

        self.status_label = ctk.CTkLabel(self.status_bar, text="Stopped")
        self.status_label.pack(side="right", padx=12, pady=4)

    def toggle_appearance(self) -> str:
        """Toggle between dark and light appearance modes."""
        self._appearance = "light" if self._appearance == "dark" else "dark"
        if ctk is not None:
            ctk.set_appearance_mode(self._appearance)
        return self._appearance


def launch_gui() -> int:
    """Launch the GestureDrive Settings GUI."""
    if ctk is None:
        log.error("GUI requires customtkinter. Install with: pip install customtkinter")
        return 1
    app = GestureDriveGUI()
    app.mainloop()
    return 0
