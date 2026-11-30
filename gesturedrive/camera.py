"""Threaded webcam capture that always serves the newest frame (low latency)."""
from __future__ import annotations

import threading

import cv2
import numpy as np


class ThreadedCamera:
    def __init__(self, index: int = 0, width: int = 640, height: int = 480) -> None:
        self._cap = cv2.VideoCapture(index)
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._frame: np.ndarray | None = None
        self._new = threading.Event()
        self._lock = threading.Lock()
        self._running = False
        self._thread = threading.Thread(target=self._loop, daemon=True)

    @property
    def opened(self) -> bool:
        return self._cap.isOpened()

    @property
    def alive(self) -> bool:
        return self._running and self._thread.is_alive()

    def start(self) -> ThreadedCamera:
        self._running = True
        self._thread.start()
        return self

    def _loop(self) -> None:
        while self._running:
            ok, frame = self._cap.read()
            if not ok:
                self._running = False
                break
            with self._lock:
                self._frame = frame
            self._new.set()

    def read(self, timeout: float = 1.0) -> np.ndarray | None:
        if not self._new.wait(timeout):
            return None
        with self._lock:
            frame, self._frame = self._frame, None
        self._new.clear()
        return frame

    def stop(self) -> None:
        self._running = False
        if self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._cap.release()
