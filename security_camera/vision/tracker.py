"""Theo dõi đối tượng qua các frame bằng DeepSORT.

Mỗi camera một tracker (chỉ giữ trạng thái: bộ lọc Kalman + danh sách ID, rất nhẹ).
Tracker KHÔNG có model ngoại hình riêng: vector ngoại hình được tính sẵn bởi AppearanceEmbedder dùng chung
(security_camera/vision/embedder.py) rồi truyền vào qua tham số `embeds`.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..config import TrackerConfig


@dataclass
class TrackedObject:
    track_id: str
    ltrb: tuple[int, int, int, int]  # left, top, right, bottom
    confidence: float
    class_id: int


class DeepSortTracker:
    def __init__(self, cfg: TrackerConfig):
        from deep_sort_realtime.deepsort_tracker import DeepSort

        self._tracker = DeepSort(
            max_age=cfg.max_age,
            n_init=cfg.n_init,
            embedder=None,  # không tạo MobileNetV2 riêng, dùng vector từ model dùng chung
        )
        self._last_conf: dict[str, float] = {}  # độ tin cậy gần nhất của mỗi ID (khi frame này không khớp)

    def update(self, detections, embeds, frame: np.ndarray) -> list[TrackedObject]:
        """Cập nhật tracker với detections của frame hiện tại và vector ngoại hình tương ứng (cùng thứ tự)."""
        if len(detections) != len(embeds):
            raise ValueError("Số detection và số vector ngoại hình phải bằng nhau")
        raw = [(list(d.ltwh), d.confidence, d.class_id) for d in detections]
        tracks = self._tracker.update_tracks(raw, embeds=list(embeds))

        h, w = frame.shape[:2]
        result = []
        for track in tracks:
            # Chỉ lấy track đã xác nhận và vừa được khớp với detection ở frame này
            if not track.is_confirmed() or track.time_since_update > 1:
                continue
            l, t, r, b = track.to_ltrb()
            l, t = max(0, int(l)), max(0, int(t))
            r, b = min(w - 1, int(r)), min(h - 1, int(b))
            if r <= l or b <= t:
                continue
            tid = str(track.track_id)
            conf = track.get_det_conf()
            if conf is not None:
                self._last_conf[tid] = float(conf)
            result.append(
                TrackedObject(
                    track_id=tid,
                    ltrb=(l, t, r, b),
                    confidence=self._last_conf.get(tid, 0.0),
                    class_id=int(track.get_det_class() or 0),
                )
            )
        # Bỏ độ tin cậy của các ID mà DeepSORT đã xoá
        existing = {str(t.track_id) for t in tracks}
        self._last_conf = {k: v for k, v in self._last_conf.items() if k in existing}
        return result
