"""Hardware-free tests for gesturedrive.camera.ThreadedCamera."""
from __future__ import annotations

import threading
import time

import cv2
import numpy as np

from gesturedrive.camera import ThreadedCamera
from tests.conftest import FakeVideoCapture


def test_camera_opened_and_properties(monkeypatch) -> None:
    cap = FakeVideoCapture(opened=True)
    monkeypatch.setattr(cv2, "VideoCapture", lambda index: cap)

    cam = ThreadedCamera(index=1, width=320, height=240)
    assert cam.opened is True
    assert cap.props[cv2.CAP_PROP_FRAME_WIDTH] == 320
    assert cap.props[cv2.CAP_PROP_FRAME_HEIGHT] == 240
    assert cap.props[cv2.CAP_PROP_BUFFERSIZE] == 1
    cam.stop()
    assert cap.released is True


def test_camera_unopened_reports_false(monkeypatch) -> None:
    cap = FakeVideoCapture(opened=False)
    monkeypatch.setattr(cv2, "VideoCapture", lambda index: cap)

    cam = ThreadedCamera(index=99)
    assert cam.opened is False
    cam.stop()


def test_camera_serves_newest_frame_only(monkeypatch) -> None:
    frame1 = np.full((10, 10, 3), 1, dtype=np.uint8)
    frame2 = np.full((10, 10, 3), 2, dtype=np.uint8)
    read_gate = threading.Event()
    frames = [frame1, frame2]

    class SlowAfterSecondCap(FakeVideoCapture):
        def read(self):
            if frames:
                f = frames.pop(0)
                if not frames:
                    # Wait briefly after delivering the second frame so consumer reads newest.
                    return True, f
                return True, f
            read_gate.wait(timeout=1.0)
            return False, None

    cap = SlowAfterSecondCap()
    monkeypatch.setattr(cv2, "VideoCapture", lambda index: cap)

    cam = ThreadedCamera(index=0).start()
    try:
        # Give producer thread time to read both frames and overwrite frame1 with frame2.
        deadline = time.monotonic() + 1.0
        while frames and time.monotonic() < deadline:
            time.sleep(0.01)
        time.sleep(0.02)
        got = cam.read(timeout=0.5)
        assert got is not None
        assert int(got[0, 0, 0]) == 2
    finally:
        read_gate.set()
        cam.stop()


def test_camera_read_timeout_returns_none(monkeypatch) -> None:
    stop_gate = threading.Event()

    class BlockingCap(FakeVideoCapture):
        def read(self):
            stop_gate.wait(timeout=1.0)
            return False, None

    monkeypatch.setattr(cv2, "VideoCapture", lambda index: BlockingCap())
    cam = ThreadedCamera(index=0).start()
    try:
        assert cam.read(timeout=0.02) is None
    finally:
        stop_gate.set()
        cam.stop()


def test_camera_stops_alive_when_capture_fails(monkeypatch) -> None:
    cap = FakeVideoCapture(frames=[])
    monkeypatch.setattr(cv2, "VideoCapture", lambda index: cap)

    cam = ThreadedCamera(index=0).start()
    try:
        deadline = time.monotonic() + 1.0
        while cam.alive and time.monotonic() < deadline:
            time.sleep(0.01)
        assert cam.alive is False
        assert cam.read(timeout=0.05) is None
    finally:
        cam.stop()
        assert cap.released is True
