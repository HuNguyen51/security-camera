"""Luồng nhận dạng dùng chung cho nhiều camera.

Thay vì mỗi camera một model, hệ thống chỉ có `workers` luồng nhận dạng (mặc định 1), mỗi luồng một model YOLO.
Camera được chia đều cho các luồng (camera thứ i -> luồng i % workers). Mỗi vòng lặp, một luồng:

  1. Chọn các camera "đến lượt" (đã đủ 1/fps_per_camera giây kể từ lần nhận dạng trước) và có frame mới.
  2. Lấy frame MỚI NHẤT của từng camera đó (frame cũ bị bỏ qua, không tồn đọng).
  3. Gọi YOLO MỘT lần cho cả lô frame (batch), tối đa max_batch frame.
  4. Trả kết quả về từng camera: camera tự chạy DeepSORT, kiểm tra vùng cấm, báo động.

Thêm camera chỉ làm tăng kích thước lô, không tạo thêm model. Một camera luôn do đúng một luồng phụ trách
nên tracker của nó không bao giờ bị gọi đồng thời từ hai luồng.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

logger = logging.getLogger(__name__)


class InferenceWorker(threading.Thread):
    def __init__(self, index: int, detector, cameras: list, fps_per_camera: float = 5.0, max_batch: int = 8,
                 stop: threading.Event | None = None):
        super().__init__(name=f"inference-{index}", daemon=True)
        self.detector = detector
        self.cameras = cameras
        self.interval = 1.0 / max(0.1, fps_per_camera)
        self.max_batch = max(1, max_batch)
        self.stop_event = stop or threading.Event()
        self._last_run: dict[str, float] = {}
        self._last_version: dict[str, int] = {}
        self._rr = 0  # xoay vòng thứ tự camera để lô nào cũng công bằng khi số camera > max_batch
        self.batch_ms = 0.0  # thời gian chạy model của lô gần nhất (để hiển thị)
        self.last_batch_size = 0

    def due_cameras(self, now: float) -> list:
        n = len(self.cameras)
        order = [self.cameras[(self._rr + i) % n] for i in range(n)] if n else []
        due = []
        for cam in order:
            if now - self._last_run.get(cam.cfg.id, 0.0) < self.interval:
                continue
            version, _ = cam.raw.get()
            if version == 0 or version == self._last_version.get(cam.cfg.id):
                continue  # chưa có frame hoặc không có frame mới
            due.append(cam)
            if len(due) >= self.max_batch:
                break
        if n:
            self._rr = (self._rr + 1) % n
        return due

    def run_once(self, now: float | None = None) -> int:
        """Chạy một lô. Trả về số camera đã xử lý (0 nếu không có camera nào đến lượt)."""
        now = time.time() if now is None else now
        batch_cams, frames = [], []
        for cam in self.due_cameras(now):
            version, item = cam.raw.get()
            if item is None:
                continue
            self._last_version[cam.cfg.id] = version
            self._last_run[cam.cfg.id] = now
            batch_cams.append(cam)
            frames.append(item[0])
        if not frames:
            return 0

        start = time.perf_counter()
        results = self.detector.detect_batch(frames)
        self.batch_ms = (time.perf_counter() - start) * 1000
        self.last_batch_size = len(frames)

        for cam, frame, detections in zip(batch_cams, frames, results):
            try:
                cam.process(frame, detections)
            except Exception:
                logger.exception("Lỗi xử lý kết quả của camera %s", cam.cfg.id)
        return len(frames)

    def run(self) -> None:
        ids = ", ".join(c.cfg.id for c in self.cameras)
        logger.info("%s phụ trách %d camera: %s", self.name, len(self.cameras), ids)
        while not self.stop_event.is_set():
            try:
                if self.run_once() == 0:
                    self.stop_event.wait(0.01)  # chưa camera nào đến lượt
            except Exception:
                logger.exception("%s gặp lỗi, thử lại sau 1 giây", self.name)
                self.stop_event.wait(1.0)


def assign_cameras(cameras: list, workers: int) -> list[list]:
    """Chia camera cho các luồng: camera thứ i -> luồng i % workers. Bỏ luồng không có camera."""
    workers = max(1, workers)
    groups = [cameras[i::workers] for i in range(workers)]
    return [g for g in groups if g]


def build_workers(cameras: list, workers: int, detector_factory: Callable, fps_per_camera: float,
                  max_batch: int, stop: threading.Event) -> list[InferenceWorker]:
    return [
        InferenceWorker(i, detector_factory(), group, fps_per_camera, max_batch, stop)
        for i, group in enumerate(assign_cameras(cameras, workers))
    ]
