"""Headless unit tests for gesturedrive.gui using mocked CustomTkinter widgets."""
from __future__ import annotations

import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import gesturedrive.config as config_mod
import gesturedrive.gui as gui_mod


class _FakeWidget:
    def __init__(self, *args, **kwargs) -> None:
        self.kwargs = dict(kwargs)
        self._text = kwargs.get("text", "")
        self._values = list(kwargs.get("values", []))
        self._value = kwargs.get("value", "")
        self._children: list[_FakeWidget] = []
        self._command = kwargs.get("command")
        self._state = kwargs.get("state", "normal")
        if args and isinstance(args[0], _FakeWidget):
            args[0]._children.append(self)

    def grid(self, *args, **kwargs) -> None:
        pass

    def grid_columnconfigure(self, *args, **kwargs) -> None:
        pass

    def grid_rowconfigure(self, *args, **kwargs) -> None:
        pass

    def grid_propagate(self, *args, **kwargs) -> None:
        pass

    def pack(self, *args, **kwargs) -> None:
        pass

    def configure(self, **kwargs) -> None:
        self.kwargs.update(kwargs)
        if "text" in kwargs:
            self._text = kwargs["text"]
        if "values" in kwargs:
            self._values = list(kwargs["values"])
        if "state" in kwargs:
            self._state = kwargs["state"]

    def set(self, value: Any) -> None:
        self._value = value

    def get(self) -> Any:
        return self._value

    def delete(self, start: Any, end: Any) -> None:
        self._value = ""

    def insert(self, index: Any, text: str) -> None:
        self._value = text

    def select(self) -> None:
        self._value = 1

    def deselect(self) -> None:
        self._value = 0

    def grab_set(self) -> None:
        pass

    def bind(self, event: str, fn) -> None:
        self._bindings = getattr(self, "_bindings", {})
        self._bindings[event] = fn

    def protocol(self, name: str, fn) -> None:
        self._protocols = getattr(self, "_protocols", {})
        self._protocols[name] = fn

    def title(self, value: str) -> None:
        self._title = value

    def geometry(self, value: str) -> None:
        self._geometry = value

    def cget(self, key: str):
        if key == "text":
            return self._text
        return self.kwargs.get(key)

    def winfo_children(self) -> list[_FakeWidget]:
        return list(self._children)

    def destroy(self) -> None:
        self._children.clear()


class _FakeTabview(_FakeWidget):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._tabs: dict[str, _FakeWidget] = {}

    def add(self, name: str) -> _FakeWidget:
        tab = _FakeWidget(self, text=name)
        self._tabs[name] = tab
        return tab


class _FakeCTkRoot(_FakeWidget):
    def __init__(self) -> None:
        super().__init__()
        self._title = ""
        self._geometry = ""
        self._protocols: dict[str, object] = {}

    def title(self, value: str) -> None:
        self._title = value

    def geometry(self, value: str) -> None:
        self._geometry = value

    def minsize(self, w: int, h: int) -> None:
        self._minsize = (w, h)

    def protocol(self, name: str, fn) -> None:
        self._protocols[name] = fn

    def after(self, ms: int, fn) -> None:
        pass

    def mainloop(self) -> None:
        pass

    def destroy(self) -> None:
        self.destroyed = True


class _FakeCTkModule(SimpleNamespace):
    CTk = _FakeCTkRoot
    CTkFrame = _FakeWidget
    CTkScrollableFrame = _FakeWidget
    CTkLabel = _FakeWidget
    CTkButton = _FakeWidget
    CTkComboBox = _FakeWidget
    CTkTabview = _FakeTabview
    CTkSlider = _FakeWidget
    CTkSwitch = _FakeWidget
    CTkEntry = _FakeWidget
    CTkSegmentedButton = _FakeWidget
    CTkToplevel = _FakeWidget
    CTkProgressBar = _FakeWidget
    CTkFont = staticmethod(lambda **kw: kw)
    set_appearance_mode = staticmethod(lambda mode: None)
    set_default_color_theme = staticmethod(lambda theme: None)


@pytest.fixture
def headless_gui(monkeypatch, tmp_path: Path):
    profiles_dir = tmp_path / "profiles"
    config_dir = tmp_path / "config"
    profiles_dir.mkdir()
    config_dir.mkdir()
    (profiles_dir / "hill_climb_racing.json").write_text(
        json.dumps(
            {
                "name": "Hill Climb Racing",
                "description": "Gas and brake",
                "bindings": {"OPEN_PALM": {"key": "right", "mode": "hold"}},
            }
        )
    )
    (profiles_dir / "slideshow.json").write_text(
        json.dumps({"name": "Slideshow", "bindings": {"PEACE": {"key": "right", "mode": "tap"}}})
    )
    (config_dir / "default.json").write_text(json.dumps({"stable_frames": 3}))

    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    errors: list[tuple[str, str]] = []
    win = gui_mod.GestureDriveGUI(
        root=_FakeCTkRoot(),
        confirm_handler=lambda _t, _m: True,
        error_handler=lambda t, m: errors.append((t, m)),
    )
    win._test_errors = errors  # type: ignore[attr-defined]
    return win, tmp_path


def test_gui_module_has_no_opencv_import() -> None:
    assert "cv2" not in gui_mod.__dict__
    assert "cv2" not in Path(gui_mod.__file__).read_text(encoding="utf-8")


def test_gui_profile_dropdown_populates_and_selects(headless_gui) -> None:
    win, _ = headless_gui
    assert win.available_profiles == ["hill_climb_racing", "slideshow"]
    assert win.selected_profile is not None
    assert win.selected_profile.name == "Hill Climb Racing"

    win.on_profile_selected("slideshow")
    assert win.selected_profile.name == "Slideshow"


def test_gui_corrupt_profile_shows_error_without_crash(headless_gui) -> None:
    win, tmp_path = headless_gui
    (tmp_path / "profiles" / "broken.json").write_text("{not valid json")
    win.refresh_profiles()
    win.on_profile_selected("broken")
    assert win.selected_profile is None
    assert "Invalid JSON" in win.profile_error_label.cget("text")


def test_gui_empty_profiles_dir_handled(headless_gui) -> None:
    win, tmp_path = headless_gui
    for p in (tmp_path / "profiles").glob("*.json"):
        p.unlink()
    win.refresh_profiles()
    assert win.selected_profile is None
    assert win.profile_name_label.cget("text") == "No profiles found"
    assert sys.version_info >= (3, 9)


def test_gui_loads_saves_and_resets_settings(headless_gui) -> None:
    win, tmp_path = headless_gui
    assert win.settings.stable_frames == 3

    win._slider_widgets["stable_frames"][0].set(6)
    win._entry_widgets["camera_index"].delete(0, "end")
    win._entry_widgets["camera_index"].insert(0, "2")
    win._switch_widgets["mirror"].deselect()
    assert win.save_settings() is True

    persisted = json.loads((tmp_path / "config" / "default.json").read_text(encoding="utf-8"))
    assert persisted["stable_frames"] == 6
    assert persisted["camera_index"] == 2
    assert persisted["mirror"] is False

    win.reset_settings()
    assert win.settings.stable_frames == 3
    assert win._entry_widgets["camera_index"].get() == "0"
    assert win._switch_widgets["mirror"].get() == 1


def test_gui_save_invalid_settings_reports_error(headless_gui) -> None:
    win, _ = headless_gui
    win._entry_widgets["frame_width"].delete(0, "end")
    win._entry_widgets["frame_width"].insert(0, "not_an_int")
    assert win.save_settings() is False
    assert "frame_width" in win.settings_status_label.cget("text")

    win._entry_widgets["frame_width"].delete(0, "end")
    win._entry_widgets["frame_width"].insert(0, "-10")
    assert win.save_settings() is False
    assert "frame_width" in win.settings_status_label.cget("text")


def test_keysym_to_pyautogui_mapping() -> None:
    assert gui_mod.keysym_to_pyautogui("Right") == "right"
    assert gui_mod.keysym_to_pyautogui("Escape") == "esc"
    assert gui_mod.keysym_to_pyautogui("Return") == "enter"
    assert gui_mod.keysym_to_pyautogui("F5") == "f5"
    assert gui_mod.keysym_to_pyautogui("A") == "a"
    assert gui_mod.keysym_to_pyautogui("Unknown_Key_99") is None


def test_gui_key_remapping_save_and_revert(headless_gui) -> None:
    win, tmp_path = headless_gui
    win.set_binding_key("PEACE", "space")
    win.set_binding_mode("PEACE", "tap")
    assert win._bindings_dirty is True
    assert win.save_profile() is True
    assert win._bindings_dirty is False

    saved = json.loads((tmp_path / "profiles" / "hill_climb_racing.json").read_text(encoding="utf-8"))
    assert saved["bindings"]["PEACE"] == {"key": "space", "mode": "tap"}

    win.clear_binding("PEACE")
    assert "PEACE" not in win._draft_bindings
    win.revert_profile()
    assert "PEACE" in win._draft_bindings


def test_gui_duplicate_key_warning(headless_gui) -> None:
    win, _ = headless_gui
    win.set_binding_key("FIST", "right")
    assert "duplicate" in win.profile_error_label.cget("text").lower()


def test_gui_engine_start_pause_stop_and_close(monkeypatch, tmp_path: Path) -> None:
    profiles_dir = tmp_path / "profiles"
    config_dir = tmp_path / "config"
    profiles_dir.mkdir()
    config_dir.mkdir()
    (profiles_dir / "hill_climb_racing.json").write_text(
        json.dumps({"name": "HCR", "bindings": {"OPEN_PALM": {"key": "right", "mode": "hold"}}})
    )
    (config_dir / "default.json").write_text(json.dumps({"stable_frames": 3}))
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    started = threading.Event()
    stopped_cleanly = threading.Event()

    def fake_runner(
        settings,
        profile,
        backend,
        *,
        stop_event,
        pause_event,
        on_status,
        dry_run,
        calibration_profile=None,
    ):
        started.set()
        on_status({"paused": False, "gesture": "OPEN_PALM", "fps": 25.0, "latency_ms": 8.0})
        stop_event.wait(timeout=2.0)
        stopped_cleanly.set()
        return 0

    root = _FakeCTkRoot()
    win = gui_mod.GestureDriveGUI(root=root, session_runner=fake_runner)
    win.dry_run_switch.select()

    assert win.start_engine() is True
    assert started.wait(timeout=1.0)
    # Double start prevented while running
    assert win.start_engine() is False
    assert win.toggle_pause() is True
    assert win.toggle_pause() is False

    win._poll_status()
    assert "25.0 FPS" in win.status_label.cget("text")

    win.on_close()
    assert stopped_cleanly.is_set()
    assert getattr(root, "destroyed", False) is True
    assert win.start_btn.cget("state") == "normal"


def test_gui_unsaved_profile_switch_and_reset_confirmation(headless_gui) -> None:
    win, _ = headless_gui
    win.set_binding_key("PEACE", "space")
    assert win._bindings_dirty is True

    win._confirm_handler = lambda _t, _m: False
    win.on_profile_selected("slideshow")
    # Cancelled switch keeps current profile and dirty edits
    assert win.selected_profile is not None
    assert win.selected_profile.name == "Hill Climb Racing"

    assert win.reset_settings() is False
    assert win.save_profile() is False


def test_gui_camera_error_and_worker_exception_dialogs(monkeypatch, tmp_path: Path) -> None:
    profiles_dir = tmp_path / "profiles"
    config_dir = tmp_path / "config"
    profiles_dir.mkdir()
    config_dir.mkdir()
    (profiles_dir / "hill_climb_racing.json").write_text(
        json.dumps({"name": "HCR", "bindings": {"OPEN_PALM": {"key": "right", "mode": "hold"}}})
    )
    (config_dir / "default.json").write_text(json.dumps({"stable_frames": 3}))
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    errors: list[tuple[str, str]] = []
    win = gui_mod.GestureDriveGUI(
        root=_FakeCTkRoot(),
        session_runner=lambda *a, **kw: 1,
        error_handler=lambda t, m: errors.append((t, m)),
    )
    win.dry_run_switch.select()
    assert win.start_engine() is True
    if win._engine_thread is not None:
        win._engine_thread.join(timeout=1.0)
    win._poll_status()
    assert any(title == "Camera Unavailable" for title, _ in errors)
    assert "Camera error" in win.status_label.cget("text")

    # Invalid settings before start triggers error dialog
    win._entry_widgets["camera_index"].delete(0, "end")
    win._entry_widgets["camera_index"].insert(0, "-5")
    assert win.start_engine() is False
    assert any(title == "Invalid Configuration" for title, _ in errors)


def test_gui_startup_corrupt_config_and_helpers(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "profiles").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "default.json").write_text("{bad json")
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    win = gui_mod.GestureDriveGUI(root=_FakeCTkRoot())
    assert "Config load error" in win.settings_status_label.cget("text")
    assert win.toggle_appearance() == "light"
    assert win.toggle_appearance() == "dark"

    # Helper coverage: format_bindings_summary and _parse_int_text empty
    empty_prof = config_mod.Profile("Empty", {})
    assert gui_mod.format_bindings_summary(empty_prof) == ["(no bindings configured)"]
    non_empty = config_mod.Profile("P", {"FIST": config_mod.Binding("a", "tap")})
    assert gui_mod.format_bindings_summary(non_empty) == ["FIST -> a (tap)"]
    with pytest.raises(config_mod.ConfigError):
        gui_mod._parse_int_text("   ", "camera_index")


def test_gui_key_capture_dialog_and_modal_builders(headless_gui) -> None:
    win, _ = headless_gui
    win._open_key_capture("PEACE")
    dialog = win.root._children[-1]
    key_handler = dialog._bindings["<KeyPress>"]
    # Invalid key shows error inside dialog without binding
    key_handler(SimpleNamespace(keysym="NoSuchKey_XYZ"))
    assert "PEACE" not in win._draft_bindings
    # Valid key binds PEACE and closes dialog
    key_handler(SimpleNamespace(keysym="F5"))
    assert win._draft_bindings["PEACE"].key == "f5"

    # Real modal builders (no handler overrides)
    win._error_handler = None
    win._confirm_handler = None
    win._show_error("Test Title", "Test Message")
    assert win._confirm("Confirm", "Proceed?") is False


def test_gui_slider_callbacks_and_worker_exception(monkeypatch, tmp_path: Path) -> None:
    (tmp_path / "profiles").mkdir()
    (tmp_path / "config").mkdir()
    (tmp_path / "profiles" / "hill_climb_racing.json").write_text(
        json.dumps({"name": "HCR", "bindings": {"OPEN_PALM": {"key": "right", "mode": "hold"}}})
    )
    (tmp_path / "config" / "default.json").write_text(json.dumps({"stable_frames": 3}))
    monkeypatch.setattr(config_mod, "ROOT", tmp_path)
    monkeypatch.setattr(gui_mod, "ctk", _FakeCTkModule())

    errors: list[tuple[str, str]] = []

    def crashing_runner(*args, **kwargs):
        raise RuntimeError("unexpected crash")

    win = gui_mod.GestureDriveGUI(
        root=_FakeCTkRoot(),
        session_runner=crashing_runner,
        error_handler=lambda t, m: errors.append((t, m)),
    )
    # Trigger slider live callback
    slider, val_lbl, _ = win._slider_widgets["detection_confidence"]
    slider._command(0.85)
    assert val_lbl.cget("text") == "0.85"

    # Worker exception surfaced via _poll_status
    win.dry_run_switch.select()
    assert win.start_engine() is True
    win._engine_thread.join(timeout=1.0)
    win._poll_status()
    assert any(t == "Engine Error" and "unexpected crash" in m for t, m in errors)

    # Start with no profile selected
    win.selected_profile = None
    assert win.start_engine() is False
    assert any(t == "Profile Required" for t, _ in errors)

    # set_binding_key rejects invalid key
    with pytest.raises(config_mod.ConfigError):
        win.set_binding_key("FIST", "not_a_key")

    # launch_gui happy path
    monkeypatch.setattr(gui_mod, "GestureDriveGUI", lambda: _FakeCTkRoot())
    assert gui_mod.launch_gui() == 0
