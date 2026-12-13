"""Khung giờ gửi cảnh báo."""
from __future__ import annotations

from datetime import time


def parse_hhmm(value: str) -> time:
    hour, minute = value.strip().split(":")
    return time(int(hour), int(minute))


def is_within_window(now: time, start: time, end: time) -> bool:
    """True nếu `now` nằm trong khung giờ [start, end).

    - start < end  (ví dụ 08:00 -> 18:00): khung giờ trong ngày.
    - start > end  (ví dụ 22:00 -> 06:00): khung giờ qua đêm.
    - start == end: coi như cả ngày.
    """
    if start == end:
        return True
    if start < end:
        return start <= now < end
    return now >= start or now < end
