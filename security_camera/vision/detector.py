"""Phát hiện người bằng YOLO (Ultralytics).

Lưu ý: mỗi camera có một instance riêng, vì model YOLO không an toàn khi dùng chung giữa nhiều luồng
(https://docs.ultralytics.com/guides/yolo-thread-safe-inference).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from ..config import ModelConfig

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    ltwh: tuple[int, int, int, int]  # left, top, width, height
    confidence: float
    class_id: int


def resolve_device(device: str) -> str:
    """'auto' -> cuda nếu có GPU NVIDIA, mps nếu là Mac Apple Silicon, ngược lại cpu."""
    if device != "auto":
        return device
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


class YoloDetector:
    def __init__(self, cfg: ModelConfig):
        from ultralytics import YOLO

        if not cfg.weights.exists():
            raise FileNotFoundError(
                f"Không tìm thấy model {cfg.weights}. Hãy đặt file .pt vào thư mục models/ "
                "(xem README)."
            )
        self.cfg = cfg
        self.device = resolve_device(cfg.device)
        self.model = YOLO(str(cfg.weights))
        self.names: dict[int, str] = dict(self.model.names)
        wanted = {c.lower() for c in cfg.classes}
        self.class_ids = [i for i, n in self.names.items() if n.lower() in wanted] or None

    def detect_batch(self, frames: list[np.ndarray]) -> list[list[Detection]]:
        """Nhận dạng nhiều frame (có thể từ nhiều camera) trong MỘT lần gọi model."""
        if not frames:
            return []
        results = self.model.predict(
            frames,
            imgsz=self.cfg.imgsz,
            conf=self.cfg.confidence,
            iou=self.cfg.iou,
            classes=self.class_ids,
            device=self.device,
            verbose=False,
        )
        return [self._to_detections(r) for r in results]

    def detect(self, frame: np.ndarray) -> list[Detection]:
        return self.detect_batch([frame])[0]

    @staticmethod
    def _to_detections(result) -> list[Detection]:
        if result.boxes is None or len(result.boxes) == 0:
            return []
        xyxy = result.boxes.xyxy.cpu().numpy().astype(int)
        confs = result.boxes.conf.cpu().numpy()
        clss = result.boxes.cls.cpu().numpy().astype(int)
        return [
            Detection((int(x1), int(y1), int(x2 - x1), int(y2 - y1)), float(c), int(k))
            for (x1, y1, x2, y2), c, k in zip(xyxy, confs, clss)
        ]
