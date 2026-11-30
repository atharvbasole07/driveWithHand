import logging

from gesturedrive.config import Binding, Profile
from gesturedrive.controller import DryRunBackend, KeyController
from gesturedrive.gestures import Gesture


class FakeBackend:
    def __init__(self):
        self.events = []

    def key_down(self, key):
        self.events.append(("down", key))

    def key_up(self, key):
        self.events.append(("up", key))


def make(clock=None):
    profile = Profile("t", {
        "OPEN_PALM": Binding("right", "hold"),
        "FIST": Binding("left", "hold"),
        "THUMBS_UP": Binding("esc", "tap"),
    })
    backend = FakeBackend()
    kwargs = {"clock": clock} if clock else {}
    return KeyController(profile, backend, tap_cooldown_ms=300, **kwargs), backend


def test_hold_switches_keys_cleanly():
    c, b = make()
    c.apply(Gesture.OPEN_PALM)
    c.apply(Gesture.FIST)
    c.apply(Gesture.NONE)
    assert b.events == [("down", "right"), ("up", "right"), ("down", "left"), ("up", "left")]


def test_repeated_gesture_does_not_repeat_events():
    c, b = make()
    for _ in range(10):
        c.apply(Gesture.OPEN_PALM)
    assert b.events == [("down", "right")]


def test_tap_fires_once_and_respects_cooldown():
    t = [0.0]
    c, b = make(clock=lambda: t[0])
    c.apply(Gesture.THUMBS_UP)
    c.apply(Gesture.NONE)
    c.apply(Gesture.THUMBS_UP)           # inside cooldown -> ignored
    assert b.events == [("down", "esc"), ("up", "esc")]
    t[0] = 1.0
    c.apply(Gesture.NONE)
    c.apply(Gesture.THUMBS_UP)           # cooldown elapsed -> fires
    assert b.events.count(("down", "esc")) == 2


def test_unbound_gesture_is_ignored():
    c, b = make()
    c.apply(Gesture.PEACE)
    assert b.events == []


def test_release_all_frees_held_key():
    c, b = make()
    c.apply(Gesture.OPEN_PALM)
    c.release_all()
    assert b.events[-1] == ("up", "right")
    assert c.active == Gesture.NONE


def test_tap_cooldown_is_independent_per_gesture():
    t = [0.0]
    profile = Profile(
        "slides",
        {
            "PEACE": Binding("right", "tap"),
            "POINT": Binding("left", "tap"),
        },
    )
    backend = FakeBackend()
    c = KeyController(profile, backend, tap_cooldown_ms=300, clock=lambda: t[0])
    c.apply(Gesture.PEACE)
    c.apply(Gesture.POINT)
    assert backend.events == [("down", "right"), ("up", "right"), ("down", "left"), ("up", "left")]


def test_dry_run_backend_logs_events(caplog):
    backend = DryRunBackend()
    with caplog.at_level(logging.INFO):
        backend.key_down("right")
        backend.key_up("right")
    messages = [rec.message for rec in caplog.records]
    assert any("key down: right" in m for m in messages)
    assert any("key up:   right" in m for m in messages)
