import pytest

from gesturedrive.gestures import Gesture, Stabilizer, classify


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
