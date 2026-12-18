"""Headless unit tests for gesturedrive.tray using mocked pystray and pynput."""
from __future__ import annotations

import threading
from pathlib import Path
from types import SimpleNamespace

import gesturedrive.tray as tray_mod
from gesturedrive.config import Settings


class _FakeMenuItem:
    def __init__(self, text, action=None, enabled=None, checked=None) -> None:
        self.text = text
        self.action = action
        self.enabled = enabled
        self.checked = checked


class _FakeMenu:
    SEPARATOR = "---"

    def __init__(self, *items) -> None:
        self.items = list(items)


class _FakeIcon:
    def __init__(self, name, icon, title, menu) -> None:
        self.name = name
        self.icon = icon
        self.title = title
        self.menu = menu
        self.stopped = False

    def run(self) -> None:
        pass

    def stop(self) -> None:
        self.stopped = True


def _fake_tray_module():
    return SimpleNamespace(Icon=_FakeIcon, Menu=_FakeMenu, MenuItem=_FakeMenuItem)


def test_tray_module_has_no_opencv_import() -> None:
    assert "cv2" not in tray_mod.__dict__
    assert "cv2" not in Path(tray_mod.__file__).read_text(encoding="utf-8")


def test_create_status_icon_colors_differ_by_state() -> None:
    running = tray_mod.create_status_icon("running")
    paused = tray_mod.create_status_icon("paused")
    stopped = tray_mod.create_status_icon("stopped")

    center = (32, 32)
    assert running.getpixel(center) != paused.getpixel(center)
    assert paused.getpixel(center) != stopped.getpixel(center)
    assert running.getpixel(center) != stopped.getpixel(center)


def test_tray_manager_menu_lifecycle_and_profile_switch() -> None:
    started = threading.Event()
    active_profiles: list[str] = []

    def fake_runner(settings, profile, backend, *, stop_event, pause_event, dry_run):
        active_profiles.append(profile.name)
        started.set()
        stop_event.wait(timeout=2.0)
        return 0

    opened_gui = {"called": False}

    def fake_gui() -> int:
        opened_gui["called"] = True
        return 0

    mgr = tray_mod.TrayManager(
        settings=Settings(show_preview=True),
        profile_name="hill_climb_racing",
        dry_run=True,
        session_runner=fake_runner,
        gui_launcher=fake_gui,
        tray_module=_fake_tray_module(),
        hotkeys_factory=lambda mapping: SimpleNamespace(
            start=lambda: None, stop=lambda: None, mapping=mapping
        ),
    )
    assert mgr.settings.show_preview is False

    menu = mgr.build_menu()
    labels = [it.text for it in menu.items if isinstance(it, _FakeMenuItem)]
    assert "Start" in labels
    assert "Stop" in labels
    assert "Pause / Resume" in labels
    assert "Profiles" in labels
    assert "Open GUI" in labels
    assert "Exit" in labels

    # Run lifecycle
    mgr.icon = _FakeIcon("GestureDrive", None, "", menu)
    assert mgr.start_engine() is True
    assert started.wait(timeout=1.0)
    assert mgr.state == "running"
    # Double start prevented
    assert mgr.start_engine() is False

    # Pause & resume
    assert mgr.toggle_pause() is True
    assert mgr.state == "paused"
    assert mgr.toggle_pause() is False
    assert mgr.state == "running"

    # Switch profile while running restarts cleanly
    started.clear()
    mgr.switch_profile("slideshow")
    assert started.wait(timeout=1.0)
    assert "Slideshow Presenter" in active_profiles

    # Open GUI callback
    assert mgr.open_gui() == 0
    assert opened_gui["called"] is True

    # Exit cleans up icon and stops engine
    mgr.exit_app()
    assert mgr.state == "stopped"
    assert mgr.icon.stopped is True


def test_hotkey_listener_debounce_and_failure_handling() -> None:
    t = [0.0]
    toggles = [0]
    stopped = {"flag": False}

    class FakeGlobalHotKeys:
        def __init__(self, mapping) -> None:
            self.mapping = mapping

        def start(self) -> None:
            pass

        def stop(self) -> None:
            stopped["flag"] = True

    listener = tray_mod.HotkeyListener(
        "<ctrl>+<shift>+g",
        lambda: toggles.__setitem__(0, toggles[0] + 1),
        debounce_ms=250,
        clock=lambda: t[0],
        hotkeys_factory=FakeGlobalHotKeys,
    )
    assert listener.start() is True
    listener._handle_press()
    t[0] = 0.1
    listener._handle_press()  # suppressed inside 250ms debounce
    t[0] = 0.4
    listener._handle_press()  # accepted
    assert toggles[0] == 2
    listener.stop()
    assert stopped["flag"] is True

    # Hook failure logs warning and returns False rather than crashing
    def failing_factory(mapping):
        raise ValueError("invalid hotkey")

    bad = tray_mod.HotkeyListener("bad", lambda: None, hotkeys_factory=failing_factory)
    assert bad.start() is False


def test_tray_run_and_launch_missing_deps(monkeypatch) -> None:
    mgr = tray_mod.TrayManager(
        settings=Settings(),
        profile_name="hill_climb_racing",
        dry_run=True,
        session_runner=lambda *a, **kw: 0,
        tray_module=_fake_tray_module(),
        hotkeys_factory=lambda mapping: SimpleNamespace(start=lambda: None, stop=lambda: None),
    )
    assert mgr.run(auto_start=True) == 0
    assert mgr.state == "stopped"

    monkeypatch.setattr(tray_mod, "pystray", None)
    assert tray_mod.launch_tray() == 1


def test_tray_build_menu_with_real_pystray() -> None:
    """Ensure every MenuItem callback signature is accepted by real pystray.MenuItem."""
    import pystray

    mgr = tray_mod.TrayManager(
        settings=Settings(),
        profile_name="hill_climb_racing",
        dry_run=True,
        session_runner=lambda *a, **kw: 0,
        tray_module=pystray,
        hotkeys_factory=lambda mapping: SimpleNamespace(start=lambda: None, stop=lambda: None),
    )
    menu = mgr.build_menu()
    assert isinstance(menu, pystray.Menu)
