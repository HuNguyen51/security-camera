"""Ô nhớ "khung hình mới nhất" dùng chung giữa các luồng.

Luồng ghi luôn ghi đè giá trị cũ (không có hàng đợi tồn đọng), nên hệ thống luôn xử lý hình ảnh
mới nhất và độ trễ không bị tăng dần khi máy xử lý chậm hơn tốc độ camera.
"""
from __future__ import annotations

import threading
from typing import Generic, TypeVar

T = TypeVar("T")


class Latest(Generic[T]):
    def __init__(self):
        self._cond = threading.Condition()
        self._value: T | None = None
        self._version = 0

    def put(self, value: T) -> None:
        with self._cond:
            self._value = value
            self._version += 1
            self._cond.notify_all()

    def get(self) -> tuple[int, T | None]:
        with self._cond:
            return self._version, self._value

    def wait_newer(self, version: int, timeout: float = 1.0) -> tuple[int, T | None]:
        """Chờ tới khi có giá trị mới hơn `version` (hoặc hết timeout)."""
        with self._cond:
            self._cond.wait_for(lambda: self._version != version, timeout=timeout)
            return self._version, self._value
