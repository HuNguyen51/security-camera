"""Đọc khung hình từ camera, tự kết nối lại khi mất tín hiệu."""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Iterator

import cv2
import numpy as np
import requests

logger = logging.getLogger(__name__)


def _iter_mjpeg(url: str, stop: threading.Event) -> Iterator[np.ndarray]:
    """Đọc luồng MJPEG qua HTTP (multipart/x-mixed-replace) bằng cách tìm marker đầu/cuối JPEG."""
    with requests.get(url, stream=True, timeout=(5, 10)) as resp:
        resp.raise_for_status()
        buffer = b""
        for chunk in resp.iter_content(chunk_size=64 * 1024):
            if stop.is_set():
                return
            buffer += chunk
            while True:
                start = buffer.find(b"\xff\xd8")
                end = buffer.find(b"\xff\xd9", start + 2) if start != -1 else -1
                if start == -1 or end == -1:
                    break
                jpg, buffer = buffer[start : end + 2], buffer[end + 2 :]
                frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                if frame is not None:
                    yield frame
            if len(buffer) > 8 * 1024 * 1024:  # dữ liệu rác, bỏ đi để tránh tràn bộ nhớ
                buffer = b""


def _iter_capture(source, stop: threading.Event) -> Iterator[np.ndarray]:
    """Webcam, RTSP hoặc file video qua OpenCV."""
    cap = cv2.VideoCapture(source)
    try:
        if not cap.isOpened():
            raise ConnectionError(f"Không mở được nguồn {source}")
        while not stop.is_set():
            ok, frame = cap.read()
            if not ok:
                raise ConnectionError("Mất tín hiệu camera")
            yield frame
    finally:
        cap.release()


class FrameReader(threading.Thread):
    def __init__(
        self,
        name: str,
        source,
        on_frame: Callable[[np.ndarray], None],
        on_status: Callable[[str, str | None], None],
        stop: threading.Event,
        retry_seconds: float = 3.0,
    ):
        super().__init__(name=f"reader-{name}", daemon=True)
        self.source = source
        self.on_frame = on_frame
        self.on_status = on_status
        self.stop_event = stop
        self.retry_seconds = retry_seconds

    def _frames(self) -> Iterator[np.ndarray]:
        if isinstance(self.source, str) and self.source.startswith(("http://", "https://")):
            return _iter_mjpeg(self.source, self.stop_event)
        return _iter_capture(self.source, self.stop_event)

    def run(self) -> None:
        while not self.stop_event.is_set():
            self.on_status("connecting", None)
            try:
                first = True
                for frame in self._frames():
                    if first:
                        self.on_status("online", None)
                        first = False
                    self.on_frame(frame)
                if self.stop_event.is_set():
                    break
                raise ConnectionError("Luồng video đã kết thúc")
            except Exception as exc:  # mất kết nối: báo trạng thái rồi thử lại
                logger.warning("%s: %s. Thử kết nối lại sau %.0fs", self.name, exc, self.retry_seconds)
                self.on_status("offline", str(exc))
                self.stop_event.wait(self.retry_seconds)
