"""Theo dõi trạng thái xâm nhập của từng người (track ID).

Một người chỉ bị tính là xâm nhập khi điểm chân (giữa cạnh dưới bounding box) nằm trong vùng cấm
liên tục ít nhất `min_dwell_seconds`. Sau khi đã cảnh báo, phải chờ `cooldown_seconds` mới cảnh báo lại.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .vision.tracker import TrackedObject


def foot_point(ltrb: tuple[int, int, int, int]) -> tuple[float, float]:
    left, _top, right, bottom = ltrb
    return ((left + right) / 2.0, float(bottom))


@dataclass
class _TrackState:
    entered_at: float | None = None
    last_seen: float = 0.0
    last_alert_at: float | None = None


@dataclass
class IntrusionResult:
    inside_ids: set[str]
    new_alerts: list[TrackedObject]


class IntrusionMonitor:
    def __init__(
        self,
        contains: Callable[[tuple[float, float]], bool],
        min_dwell_seconds: float = 1.0,
        cooldown_seconds: float = 30.0,
        forget_after_seconds: float = 5.0,
    ):
        self._contains = contains
        self.min_dwell = min_dwell_seconds
        self.cooldown = cooldown_seconds
        self.forget_after = forget_after_seconds
        self._states: dict[str, _TrackState] = {}

    def update(self, tracks: Iterable[TrackedObject], now: float) -> IntrusionResult:
        inside_ids: set[str] = set()
        new_alerts: list[TrackedObject] = []

        for track in tracks:
            state = self._states.setdefault(track.track_id, _TrackState())
            state.last_seen = now

            if not self._contains(foot_point(track.ltrb)):
                state.entered_at = None
                continue

            inside_ids.add(track.track_id)
            if state.entered_at is None:
                state.entered_at = now

            dwelled = now - state.entered_at >= self.min_dwell
            cooled = state.last_alert_at is None or now - state.last_alert_at >= self.cooldown
            if dwelled and cooled:
                state.last_alert_at = now
                new_alerts.append(track)

        # Dọn trạng thái của những người đã biến mất khỏi khung hình
        for track_id in [tid for tid, s in self._states.items() if now - s.last_seen > self.forget_after]:
            del self._states[track_id]

        return IntrusionResult(inside_ids=inside_ids, new_alerts=new_alerts)
