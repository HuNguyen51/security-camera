"""Vùng cấm (ROI): lưu/đọc file và kiểm tra một điểm có nằm trong vùng hay không."""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class Zone:
    name: str
    points: list[tuple[int, int]]

    def contains(self, point: tuple[float, float]) -> bool:
        polygon = np.asarray(self.points, dtype=np.float32)
        return cv2.pointPolygonTest(polygon, (float(point[0]), float(point[1])), False) >= 0

    def to_dict(self) -> dict:
        return {"name": self.name, "points": [list(p) for p in self.points]}


def parse_zones(data: dict) -> list[Zone]:
    """Kiểm tra và chuyển dữ liệu JSON thành danh sách Zone. Báo lỗi ValueError nếu sai định dạng."""
    if not isinstance(data, dict) or not isinstance(data.get("zones"), list):
        raise ValueError("Dữ liệu phải có dạng {\"zones\": [...]}")
    zones = []
    for i, item in enumerate(data["zones"]):
        points = item.get("points") if isinstance(item, dict) else None
        if not isinstance(points, list) or len(points) < 3:
            raise ValueError(f"Vùng thứ {i + 1} cần ít nhất 3 điểm")
        try:
            pts = [(int(round(float(p[0]))), int(round(float(p[1])))) for p in points]
        except (TypeError, ValueError, IndexError):
            raise ValueError(f"Toạ độ của vùng thứ {i + 1} không hợp lệ") from None
        name = str(item.get("name") or f"Vùng {i + 1}")[:50]
        zones.append(Zone(name=name, points=pts))
    return zones


MODE_FULL_FRAME = "full_frame"  # cả khung hình là vùng cấm
MODE_ZONES = "zones"            # chỉ các vùng tự vẽ là vùng cấm
MODES = (MODE_FULL_FRAME, MODE_ZONES)


def parse_mode(data: dict, zones: list[Zone]) -> str:
    """Đọc chế độ vùng cấm. File cũ không có "mode": có vùng thì dùng vùng, chưa có thì toàn khung hình."""
    mode = data.get("mode") if isinstance(data, dict) else None
    if mode is None:
        return MODE_ZONES if zones else MODE_FULL_FRAME
    if mode not in MODES:
        raise ValueError(f"Chế độ vùng cấm phải là một trong {MODES}")
    return mode


class ZoneStore:
    """Vùng cấm của một camera, an toàn khi nhiều luồng cùng đọc/ghi.

    Chế độ "full_frame": người ở bất kỳ đâu trong khung hình đều bị tính là xâm nhập.
    Chế độ "zones": chỉ tính trong các vùng đã vẽ. Nếu chưa vẽ vùng nào, hệ thống vẫn dùng toàn khung hình
    để camera không bao giờ bị bỏ trống mà không ai biết.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._mode, self._zones = self._load()

    def _load(self) -> tuple[str, list[Zone]]:
        if not self.path.exists():
            return MODE_FULL_FRAME, []
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        zones = parse_zones(data)
        return parse_mode(data, zones), zones

    @property
    def zones(self) -> list[Zone]:
        with self._lock:
            return list(self._zones)

    @property
    def mode(self) -> str:
        with self._lock:
            return self._mode

    @property
    def full_frame(self) -> bool:
        """True nếu đang thực sự dùng toàn khung hình làm vùng cấm."""
        with self._lock:
            return self._mode == MODE_FULL_FRAME or not self._zones

    @property
    def active_zones(self) -> list[Zone]:
        """Các vùng đang có hiệu lực (rỗng khi dùng toàn khung hình)."""
        return [] if self.full_frame else self.zones

    def replace(self, zones: list[Zone], mode: str) -> None:
        if mode not in MODES:
            raise ValueError(f"Chế độ vùng cấm phải là một trong {MODES}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"mode": mode, "zones": [z.to_dict() for z in zones]}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)  # ghi nguyên tử, không bao giờ để lại file hỏng
        with self._lock:
            self._mode, self._zones = mode, list(zones)

    def contains(self, point: tuple[float, float]) -> bool:
        if self.full_frame:
            return True  # điểm chân luôn nằm trong khung hình
        return any(zone.contains(point) for zone in self.zones)

    def to_dict(self) -> dict:
        return {"mode": self.mode, "full_frame": self.full_frame, "zones": [z.to_dict() for z in self.zones]}
