import logging

from gesturedrive.config import Binding, Profile
from gesturedrive.controller import DryRunBackend, KeyController
from gesturedrive.gestures import Gesture, HandRole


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


def test_two_hand_simultaneous_holds_and_selective_release():
    profile = Profile(
        "two",
        {
            "OPEN_PALM": Binding("right", "hold", "left"),
            "FIST": Binding("space", "hold", "right"),
        },
    )
    b = FakeBackend()
    c = KeyController(profile, b)
    c.apply(Gesture.OPEN_PALM, HandRole.LEFT)
    c.apply(Gesture.FIST, HandRole.RIGHT)
    assert b.events == [("down", "right"), ("down", "space")]

    # Releasing left hand keeps right hand key held
    c.release_hand(HandRole.LEFT)
    assert b.events == [("down", "right"), ("down", "space"), ("up", "right")]
    assert c.active_for(HandRole.LEFT) == Gesture.NONE
    assert c.active_for(HandRole.RIGHT) == Gesture.FIST

    c.release_all()
    assert b.events[-1] == ("up", "space")


def test_two_hand_shared_key_refcount_and_independent_tap_cooldown():
    t = [0.0]
    profile = Profile(
        "shared",
        {
            "PEACE": Binding("space", "hold"),
            "POINT": Binding("enter", "tap"),
        },
    )
    b = FakeBackend()
    c = KeyController(profile, b, tap_cooldown_ms=300, clock=lambda: t[0])

    # Both hands hold "space" via "any" binding; releasing one must keep "space" down
    c.apply(Gesture.PEACE, HandRole.LEFT)
    c.apply(Gesture.PEACE, HandRole.RIGHT)
    assert b.events == [("down", "space")]
    c.release_hand(HandRole.LEFT)
    assert b.events == [("down", "space")]
    c.release_hand(HandRole.RIGHT)
    assert b.events == [("down", "space"), ("up", "space")]

    # Independent tap cooldowns per hand
    b.events.clear()
    c.apply(Gesture.POINT, HandRole.LEFT)
    c.apply(Gesture.POINT, HandRole.RIGHT)
    assert b.events == [("down", "enter"), ("up", "enter"), ("down", "enter"), ("up", "enter")]
