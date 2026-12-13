"""Phát sự kiện tới các trình duyệt đang mở dashboard (Server-Sent Events)."""
from __future__ import annotations

import queue
import threading


class EventBus:
    def __init__(self, max_queue: int = 100):
        self._subs: set[queue.Queue] = set()
        self._lock = threading.Lock()
        self._max_queue = max_queue

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=self._max_queue)
        with self._lock:
            self._subs.add(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            self._subs.discard(q)

    def publish(self, kind: str, data) -> None:
        with self._lock:
            subs = list(self._subs)
        for q in subs:
            try:
                q.put_nowait((kind, data))
            except queue.Full:  # trình duyệt đọc quá chậm: bỏ tin cũ nhất
                try:
                    q.get_nowait()
                    q.put_nowait((kind, data))
                except (queue.Empty, queue.Full):
                    pass
