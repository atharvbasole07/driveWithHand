import pytest

from gesturedrive.gestures import (
    Gesture,
    HandRole,
    HandState,
    MultiHandStabilizer,
    Stabilizer,
    classify,
    classify_hands,
    resolve_hand_role,
)


@pytest.mark.parametrize("fingers,expected", [
    ([1, 1, 1, 1, 1], Gesture.OPEN_PALM),
    ([0, 1, 1, 1, 1], Gesture.OPEN_PALM),
    ([0, 0, 0, 0, 0], Gesture.FIST),
    ([0, 1, 0, 0, 0], Gesture.POINT),
    ([0, 1, 1, 0, 0], Gesture.PEACE),
    ([1, 0, 0, 0, 0], Gesture.THUMBS_UP),
    ([1, 1, 0, 0, 0], Gesture.NONE),
    ([1, 1], Gesture.NONE),
])
def test_classify(fingers, expected):
    assert classify(fingers) == expected


def test_stabilizer_requires_consecutive_frames():
    s = Stabilizer(required=3, none_required=2)
    assert s.update(Gesture.FIST) == Gesture.NONE
    assert s.update(Gesture.FIST) == Gesture.NONE
    assert s.update(Gesture.FIST) == Gesture.FIST


def test_stabilizer_ignores_flicker():
    s = Stabilizer(required=3, none_required=2)
    for g in (Gesture.FIST, Gesture.OPEN_PALM, Gesture.FIST, Gesture.OPEN_PALM):
        assert s.update(g) == Gesture.NONE


def test_stabilizer_releases_when_hand_lost():
    s = Stabilizer(required=1, none_required=2)
    assert s.update(Gesture.OPEN_PALM) == Gesture.OPEN_PALM
    assert s.update(Gesture.NONE) == Gesture.OPEN_PALM
    assert s.update(Gesture.NONE) == Gesture.NONE


def test_stabilizer_rejects_bad_args():
    with pytest.raises(ValueError):
        Stabilizer(0, 1)


def test_resolve_hand_role_and_hand_state():
    assert resolve_hand_role("Left") == HandRole.LEFT
    assert resolve_hand_role("Right") == HandRole.RIGHT
    assert resolve_hand_role("Left", flip=True) == HandRole.RIGHT
    assert resolve_hand_role("Right", flip=True) == HandRole.LEFT
    assert resolve_hand_role("unknown") is None

    state = HandState(HandRole.LEFT, Gesture.POINT, (0, 1, 0, 0, 0))
    assert state.role == HandRole.LEFT
    assert state.gesture == Gesture.POINT


def test_classify_hands_zero_one_two_and_duplicate():
    assert classify_hands([]) == {HandRole.LEFT: Gesture.NONE, HandRole.RIGHT: Gesture.NONE}
    assert classify_hands([(HandRole.LEFT, [0, 0, 0, 0, 0])]) == {
        HandRole.LEFT: Gesture.FIST,
        HandRole.RIGHT: Gesture.NONE,
    }
    assert classify_hands(
        [
            (HandRole.LEFT, [1, 1, 1, 1, 1]),
            (HandRole.RIGHT, [0, 1, 1, 0, 0]),
        ]
    ) == {
        HandRole.LEFT: Gesture.OPEN_PALM,
        HandRole.RIGHT: Gesture.PEACE,
    }
    # Duplicate role ignores second entry rather than overwriting first
    assert classify_hands(
        [
            (HandRole.LEFT, [0, 0, 0, 0, 0]),
            (HandRole.LEFT, [1, 1, 1, 1, 1]),
        ]
    ) == {HandRole.LEFT: Gesture.FIST, HandRole.RIGHT: Gesture.NONE}


def test_multi_hand_stabilizer_independence():
    ms = MultiHandStabilizer(required=2, none_required=2)
    assert ms.update({HandRole.LEFT: Gesture.FIST, HandRole.RIGHT: Gesture.PEACE}) == {
        HandRole.LEFT: Gesture.NONE,
        HandRole.RIGHT: Gesture.NONE,
    }
    assert ms.update({HandRole.LEFT: Gesture.FIST, HandRole.RIGHT: Gesture.PEACE}) == {
        HandRole.LEFT: Gesture.FIST,
        HandRole.RIGHT: Gesture.PEACE,
    }
    # Losing left hand does not affect right hand
    ms.update({HandRole.LEFT: Gesture.NONE, HandRole.RIGHT: Gesture.PEACE})
    out = ms.update({HandRole.LEFT: Gesture.NONE, HandRole.RIGHT: Gesture.PEACE})
    assert out == {HandRole.LEFT: Gesture.NONE, HandRole.RIGHT: Gesture.PEACE}
    ms.reset()
    assert ms.stable == {HandRole.LEFT: Gesture.NONE, HandRole.RIGHT: Gesture.NONE}
