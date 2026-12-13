"""Model ngoại hình (MobileNetV2) dùng chung cho tracker DeepSORT của mọi camera.

DeepSORT cần một vector đặc trưng ngoại hình (1280 số) cho mỗi người để nhận ra "người này là người lúc nãy".
Thư viện deep_sort_realtime mặc định tạo một MobileNetV2 riêng trong MỖI tracker, tức N camera thì N model
và ảnh người được xử lý lần lượt từng camera. Ở đây chỉ có MỘT model cho mỗi luồng nhận dạng: ảnh người cắt từ
tất cả camera trong cùng lô được đưa vào model một lần, rồi vector được trả về tracker của đúng camera.
"""
from __future__ import annotations

import numpy as np

MIN_CROP_SIZE = 4  # bỏ hộp quá nhỏ (vài pixel), không đủ thông tin ngoại hình


def crop_people(frame: np.ndarray, detections) -> tuple[list, list[np.ndarray]]:
    """Cắt ảnh từng người từ frame. Trả về (detections hợp lệ, ảnh cắt) theo cùng thứ tự."""
    h, w = frame.shape[:2]
    kept, crops = [], []
    for det in detections:
        l, t, bw, bh = det.ltwh
        x1, y1 = max(0, l), max(0, t)
        x2, y2 = min(w, l + bw), min(h, t + bh)
        if x2 - x1 < MIN_CROP_SIZE or y2 - y1 < MIN_CROP_SIZE:
            continue
        kept.append(det)
        crops.append(frame[y1:y2, x1:x2])
    return kept, crops


class AppearanceEmbedder:
    def __init__(self, device: str = "cpu", max_batch: int = 32):
        import torch
        from deep_sort_realtime.embedder.embedder_pytorch import MobileNetv2_Embedder

        # Thư viện chỉ tự chuyển sang GPU NVIDIA; ở đây tự đặt thiết bị để dùng được cả mps (Mac M1/M2)
        self._base = MobileNetv2_Embedder(half=False, max_batch_size=max_batch, bgr=True, gpu=False)
        self._torch = torch
        self.device = device if device in ("cpu", "cuda", "mps") else "cpu"
        try:
            self._base.model.to(self.device)
        except Exception:
            self.device = "cpu"
            self._base.model.to("cpu")
        self.max_batch = max_batch

    def embed(self, crops: list[np.ndarray]) -> list[np.ndarray]:
        """Một lần gọi model cho cả danh sách ảnh người (chia nhỏ nếu vượt max_batch)."""
        if not crops:
            return []
        torch = self._torch
        tensors = [self._base.preprocess(c) for c in crops]
        feats: list[np.ndarray] = []
        with torch.inference_mode():
            for i in range(0, len(tensors), self.max_batch):
                batch = torch.cat(tensors[i : i + self.max_batch], dim=0).to(self.device)
                feats.extend(self._base.model(batch).float().cpu().numpy())
        return feats
