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


class ZoneStore:
    """Giữ danh sách vùng cấm của một camera, an toàn khi nhiều luồng cùng đọc/ghi."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._zones: list[Zone] = self._load()

    def _load(self) -> list[Zone]:
        if not self.path.exists():
            return []
        with open(self.path, "r", encoding="utf-8") as f:
            return parse_zones(json.load(f))

    @property
    def zones(self) -> list[Zone]:
        with self._lock:
            return list(self._zones)

    def replace(self, zones: list[Zone]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"zones": [z.to_dict() for z in zones]}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)  # ghi nguyên tử, không bao giờ để lại file hỏng
        with self._lock:
            self._zones = list(zones)

    def contains(self, point: tuple[float, float]) -> bool:
        return any(zone.contains(point) for zone in self.zones)
