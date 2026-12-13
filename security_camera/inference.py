"""Luồng nhận dạng dùng chung cho nhiều camera.

Thay vì mỗi camera một bộ model, hệ thống chỉ có `workers` luồng nhận dạng (mặc định 1). Mỗi luồng có đúng
2 model: YOLO (phát hiện người) và MobileNetV2 (đặc trưng ngoại hình cho DeepSORT).
Camera được chia đều cho các luồng (camera thứ i -> luồng i % workers). Mỗi vòng lặp, một luồng:

  1. Chọn các camera "đến lượt" (đã đủ 1/fps_per_camera giây kể từ lần nhận dạng trước) và có frame mới.
  2. Lấy frame MỚI NHẤT của từng camera đó (frame cũ bị bỏ qua, không tồn đọng).
  3. YOLO: MỘT lần gọi model cho cả lô frame (tối đa max_batch frame) -> hộp người của từng frame.
  4. Cắt ảnh từng người ở TẤT CẢ frame trong lô, ghi nhớ ảnh nào thuộc camera nào.
  5. MobileNetV2: MỘT lần gọi model cho toàn bộ ảnh người -> vector ngoại hình.
  6. Chia vector về đúng camera; camera chạy tracker DeepSORT riêng của nó, kiểm tra vùng cấm, báo động.

Thêm camera chỉ làm tăng kích thước lô, không tạo thêm model. Một camera luôn do đúng một luồng phụ trách
nên tracker của nó không bao giờ bị gọi đồng thời từ hai luồng.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from .vision.embedder import crop_people

logger = logging.getLogger(__name__)


class InferenceWorker(threading.Thread):
    def __init__(self, index: int, detector, embedder, cameras: list, fps_per_camera: float = 5.0,
                 max_batch: int = 8, stop: threading.Event | None = None):
        super().__init__(name=f"inference-{index}", daemon=True)
        self.detector = detector
        self.embedder = embedder
        self.cameras = cameras
        self.interval = 1.0 / max(0.1, fps_per_camera)
        self.max_batch = max(1, max_batch)
        self.stop_event = stop or threading.Event()
        self._last_run: dict[str, float] = {}
        self._last_version: dict[str, int] = {}
        self._rr = 0  # xoay vòng thứ tự camera để lô nào cũng công bằng khi số camera > max_batch
        # Số liệu của lô gần nhất (hiển thị ở tab Hệ thống)
        self.last_batch_size = 0
        self.last_crops = 0
        self.detect_ms = 0.0
        self.embed_ms = 0.0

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

        # Bước 3: YOLO cho cả lô frame
        t0 = time.perf_counter()
        all_detections = self.detector.detect_batch(frames)
        t1 = time.perf_counter()

        # Bước 4: cắt ảnh người ở mọi frame, ghi nhớ khoảng [start, end) của từng camera trong danh sách chung
        per_camera, all_crops = [], []
        for frame, detections in zip(frames, all_detections):
            kept, crops = crop_people(frame, detections)
            per_camera.append((kept, len(all_crops), len(all_crops) + len(crops)))
            all_crops.extend(crops)

        # Bước 5: MobileNetV2 cho toàn bộ ảnh người của cả lô
        all_embeds = self.embedder.embed(all_crops)
        t2 = time.perf_counter()

        self.last_batch_size, self.last_crops = len(frames), len(all_crops)
        self.detect_ms, self.embed_ms = (t1 - t0) * 1000, (t2 - t1) * 1000

        # Bước 6: trả kết quả về đúng camera
        for cam, frame, (kept, start, end) in zip(batch_cams, frames, per_camera):
            try:
                cam.process(frame, kept, all_embeds[start:end])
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


def build_workers(cameras: list, workers: int, detector_factory: Callable, embedder_factory: Callable,
                  fps_per_camera: float, max_batch: int, stop: threading.Event) -> list[InferenceWorker]:
    """Mỗi luồng một detector (YOLO) và một embedder (MobileNetV2) riêng: model không dùng chung giữa các luồng."""
    return [
        InferenceWorker(i, detector_factory(), embedder_factory(), group, fps_per_camera, max_batch, stop)
        for i, group in enumerate(assign_cameras(cameras, workers))
    ]
