"""System tray integration and global hotkey listener (free of OpenCV imports)."""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from typing import Any

from .config import ConfigError, Profile, Settings, list_profiles, resolve_profile_path

log = logging.getLogger("gesturedrive")

try:
    import pystray
except ImportError:  # pragma: no cover
    pystray = None  # type: ignore[assignment]

try:
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]

_STATE_COLORS: dict[str, tuple[int, int, int, int]] = {
    "running": (46, 204, 113, 255),
    "paused": (241, 196, 15, 255),
    "stopped": (231, 76, 60, 255),
}


def create_status_icon(state: str, size: int = 64) -> Any:
    """Create an in-memory RGBA status badge icon for the given engine state."""
    if Image is None or ImageDraw is None:
        raise RuntimeError("Pillow is not installed. Run: pip install Pillow")
    color = _STATE_COLORS.get(state, _STATE_COLORS["stopped"])
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = max(4, size // 10)
    draw.ellipse((pad, pad, size - pad, size - pad), fill=color, outline=(255, 255, 255, 230), width=3)
    return img


class HotkeyListener:
    """Debounced OS-wide global hotkey wrapper using pynput."""

    def __init__(
        self,
        hotkey: str,
        on_toggle: Callable[[], object],
        *,
        debounce_ms: int = 250,
        clock: Callable[[], float] = time.monotonic,
        hotkeys_factory: Callable[[dict[str, Callable[[], None]]], Any] | None = None,
    ) -> None:
        self.hotkey = hotkey
        self._on_toggle = on_toggle
        self._debounce_s = max(0, debounce_ms) / 1000.0
        self._clock = clock
        self._hotkeys_factory = hotkeys_factory
        self._last_trigger = -1e9
        self._listener: Any | None = None

    def _handle_press(self) -> None:
        now = self._clock()
        if now - self._last_trigger < self._debounce_s:
            return
        self._last_trigger = now
        self._on_toggle()

    def start(self) -> bool:
        """Start listening for the configured hotkey; returns False on hook error."""
        if self._listener is not None:
            return True
        factory = self._hotkeys_factory
        if factory is None:
            try:
                from pynput.keyboard import GlobalHotKeys

                factory = GlobalHotKeys
            except ImportError:
                log.warning("pynput not installed; global hotkey disabled.")
                return False
        try:
            listener = factory({self.hotkey: self._handle_press})
            listener.start()
            self._listener = listener
            log.info("Registered global hotkey: %s", self.hotkey)
            return True
        except (ValueError, OSError, RuntimeError) as exc:
            log.warning("Could not register global hotkey %r: %s", self.hotkey, exc)
            self._listener = None
            return False

    def stop(self) -> None:
        """Stop the background hotkey listener cleanly."""
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                log.exception("Failed stopping hotkey listener")
            finally:
                self._listener = None


class TrayManager:
    """Manages GestureDrive background engine lifecycle from a system tray icon."""

    def __init__(
        self,
        settings: Settings | None = None,
        profile_name: str = "hill_climb_racing",
        *,
        dry_run: bool = False,
        session_runner: Callable[..., int] | None = None,
        gui_launcher: Callable[[], int] | None = None,
        tray_module: Any | None = None,
        hotkeys_factory: Callable[[dict[str, Callable[[], None]]], Any] | None = None,
    ) -> None:
        self._tray = tray_module if tray_module is not None else pystray
        if self._tray is None:
            raise RuntimeError("pystray is not installed. Run: pip install pystray")
        base_settings = settings if settings is not None else Settings.load()
        self.settings = replace(base_settings, show_preview=False)
        self.profile_name = profile_name
        self.dry_run = dry_run
        self._session_runner = session_runner
        self._gui_launcher = gui_launcher

        self._stop_event: threading.Event | None = None
        self._pause_event: threading.Event | None = None
        self._thread: threading.Thread | None = None
        self._state = "stopped"
        self.icon: Any | None = None
        self.hotkey_listener = HotkeyListener(
            self.settings.global_hotkey,
            self.toggle_pause,
            hotkeys_factory=hotkeys_factory,
        )

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _update_icon(self, state: str) -> None:
        self._state = state
        if self.icon is not None:
            self.icon.icon = create_status_icon(state)
            self.icon.title = f"GestureDrive - {state.capitalize()} ({self.profile_name})"

    def start_engine(self) -> bool:
        """Start the gesture recognition worker thread if not already active."""
        if self.is_running:
            return False
        profile = Profile.load(resolve_profile_path(self.profile_name))
        from .controller import DryRunBackend, PyAutoGUIBackend

        backend = DryRunBackend() if self.dry_run else PyAutoGUIBackend()
        runner = self._session_runner
        if runner is None:
            from .app import run_session

            runner = run_session

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._update_icon("running")

        def _worker() -> None:
            try:
                runner(
                    self.settings,
                    profile,
                    backend,
                    stop_event=self._stop_event,
                    pause_event=self._pause_event,
                    dry_run=self.dry_run,
                )
            except Exception:
                log.exception("Tray engine worker failed")
            finally:
                self._update_icon("stopped")

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()
        return True

    def stop_engine(self) -> None:
        """Stop the gesture engine and wait cleanly for held-key release."""
        if self._stop_event is not None:
            self._stop_event.set()
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._update_icon("stopped")

    def toggle_pause(self) -> bool:
        """Toggle pause state while engine is running; returns True if paused."""
        if not self.is_running or self._pause_event is None:
            return False
        if self._pause_event.is_set():
            self._pause_event.clear()
            self._update_icon("running")
            return False
        self._pause_event.set()
        self._update_icon("paused")
        return True

    def switch_profile(self, name: str) -> None:
        """Switch active profile, restarting the engine if currently running."""
        if not name:
            return
        resolve_profile_path(name)
        was_running = self.is_running
        if was_running:
            self.stop_engine()
        self.profile_name = name
        self._update_icon(self._state)
        if was_running:
            self.start_engine()

    def open_gui(self) -> int:
        """Launch the Settings GUI window."""
        if self._gui_launcher is not None:
            return self._gui_launcher()
        from .gui import launch_gui

        return launch_gui()

    def build_menu(self) -> Any:
        """Build the dynamic pystray right-click menu."""
        menu_cls = self._tray.Menu
        item_cls = self._tray.MenuItem

        def _make_profile_item(pname: str) -> Any:
            def _on_select(_icon: Any, _item: Any) -> None:
                self.switch_profile(pname)

            def _is_checked(_item: Any) -> bool:
                return self.profile_name == pname

            return item_cls(pname, _on_select, checked=_is_checked)

        profile_items = [_make_profile_item(p) for p in list_profiles()]
        return menu_cls(
            item_cls("Start", lambda _i, _it: self.start_engine(), enabled=lambda _it: not self.is_running),
            item_cls("Stop", lambda _i, _it: self.stop_engine(), enabled=lambda _it: self.is_running),
            item_cls(
                "Pause / Resume",
                lambda _i, _it: self.toggle_pause(),
                enabled=lambda _it: self.is_running,
            ),
            menu_cls.SEPARATOR,
            item_cls("Profiles", menu_cls(*profile_items)) if profile_items else item_cls("No Profiles", None),
            menu_cls.SEPARATOR,
            item_cls("Open GUI", lambda _i, _it: self.open_gui()),
            menu_cls.SEPARATOR,
            item_cls("Exit", lambda _i, _it: self.exit_app()),
        )

    def exit_app(self) -> None:
        """Stop the engine, global hotkey listener, and tray icon."""
        self.hotkey_listener.stop()
        self.stop_engine()
        if self.icon is not None:
            self.icon.stop()

    def run(self, auto_start: bool = True) -> int:
        """Create the tray icon, register hotkey, start recognition, and enter loop."""
        self.icon = self._tray.Icon(
            "GestureDrive",
            create_status_icon(self._state),
            f"GestureDrive - {self._state.capitalize()} ({self.profile_name})",
            menu=self.build_menu(),
        )
        self.hotkey_listener.start()
        if auto_start:
            self.start_engine()
        try:
            self.icon.run()
        finally:
            self.hotkey_listener.stop()
            self.stop_engine()
        return 0


def launch_tray(
    settings: Settings | None = None,
    profile_name: str = "hill_climb_racing",
    *,
    dry_run: bool = False,
) -> int:
    """Entry point for `--tray` CLI mode."""
    if pystray is None or Image is None:
        log.error("Tray mode requires pystray and Pillow. Install with: pip install pystray Pillow")
        return 1
    try:
        manager = TrayManager(settings=settings, profile_name=profile_name, dry_run=dry_run)
        return manager.run(auto_start=True)
    except ConfigError as exc:
        log.error("Config error: %s", exc)
        return 2
