"""Xử lý một sự kiện xâm nhập: lưu ảnh, ghi lịch sử, gửi thông báo (ở luồng nền, không chặn video)."""
from __future__ import annotations

import logging
import queue
import threading
import time
from datetime import datetime

import cv2
import numpy as np

from ..schedule import is_within_window, parse_hhmm
from .bus import EventBus
from .event_store import EventStore
from .notifier import EmailNotifier
from .settings import SettingsStore

logger = logging.getLogger(__name__)


class AlertService:
    def __init__(self, store: EventStore, settings: SettingsStore, notifier: EmailNotifier,
                 bus: EventBus, default_recipient: str = "", email_min_interval: float = 60.0,
                 mqtt=None):
        self.store = store
        self.settings = settings
        self.notifier = notifier
        self.bus = bus
        self.default_recipient = default_recipient
        self.email_min_interval = email_min_interval
        self.mqtt = mqtt  # MqttPublisher hoặc None
        self._last_email_at: dict[str, float] = {}
        self._jobs: queue.Queue = queue.Queue(maxsize=200)
        self._worker = threading.Thread(target=self._run, name="alert-worker", daemon=True)
        self._stopped = threading.Event()

    def start(self) -> None:
        self._worker.start()

    def stop(self) -> None:
        self._stopped.set()
        self._jobs.put(None)
        self._worker.join(timeout=5)

    def report(self, camera_id: str, camera_name: str, track_id: str, confidence: float,
               frame: np.ndarray, ltrb: tuple[int, int, int, int]) -> None:
        """Được gọi từ luồng xử lý camera. Chỉ đẩy việc vào hàng đợi rồi trả về ngay."""
        try:
            self._jobs.put_nowait((camera_id, camera_name, track_id, confidence, frame.copy(), ltrb, time.time()))
        except queue.Full:
            logger.warning("Hàng đợi cảnh báo đầy, bỏ qua sự kiện của %s/%s", camera_id, track_id)

    # ---- chạy trong luồng nền ----
    def _run(self) -> None:
        while not self._stopped.is_set():
            job = self._jobs.get()
            if job is None:
                break
            try:
                self._handle(*job)
            except Exception:
                logger.exception("Lỗi khi xử lý cảnh báo")

    def _handle(self, camera_id, camera_name, track_id, confidence, frame, ltrb, ts) -> None:
        name = f"{camera_id}_{datetime.fromtimestamp(ts).strftime('%Y%m%d_%H%M%S_%f')}_id{track_id}.jpg"
        snapshot = self.store.snapshot_dir / name
        l, t, r, b = ltrb
        annotated = frame.copy()
        cv2.rectangle(annotated, (l, t), (r, b), (0, 0, 255), 3)
        cv2.putText(annotated, f"ID {track_id}", (l, max(20, t - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (0, 0, 255), 2)
        cv2.imwrite(str(snapshot), annotated)

        status = self._decide(camera_id, ts)
        event = self.store.add(camera_id, camera_name, track_id, confidence, name, ts, status)
        logger.warning("XÂM NHẬP: %s, ID %s (%.0f%%), thông báo: %s", camera_name, track_id,
                       confidence * 100, status)
        self.bus.publish("intrusion", event)

        if status == "pending":
            settings = self.settings.get()
            to = settings.get("email") or self.default_recipient
            body = (
                f"Hệ thống phát hiện người xâm nhập vùng cấm.\n\n"
                f"Camera: {camera_name}\nThời gian: {event['time']}\n"
                f"Mã đối tượng: {track_id}\nĐộ tin cậy: {confidence * 100:.1f}%\n\n"
                f"Ảnh chụp được đính kèm."
            )
            result = self.notifier.send(to, f"[CẢNH BÁO] Xâm nhập tại {camera_name}", body, [snapshot])
            if result in ("sent", "simulated"):
                self._last_email_at[camera_id] = ts
            event = self.store.set_status(event["id"], result)
            self.bus.publish("intrusion_update", event)

        if self.mqtt is not None:
            try:
                self.mqtt.publish_event(event, snapshot)
            except Exception:
                logger.exception("Không gửi được sự kiện qua MQTT")

    def _decide(self, camera_id: str, ts: float) -> str:
        """Quyết định có gửi thông báo không. 'pending' = sẽ gửi."""
        s = self.settings.get()
        if not s["enableNotifications"]:
            return "disabled"
        if not s["notifyAllDay"]:
            now = datetime.fromtimestamp(ts).time()
            if not is_within_window(now, parse_hhmm(s["startTime"]), parse_hhmm(s["endTime"])):
                return "outside_schedule"
        last = self._last_email_at.get(camera_id)
        if last is not None and ts - last < self.email_min_interval:
            return "throttled"
        return "pending"

    def send_test(self) -> str:
        s = self.settings.get()
        to = s.get("email") or self.default_recipient
        return self.notifier.send(to, "[THỬ] Email kiểm tra từ hệ thống camera",
                                  "Đây là email thử. Nếu bạn nhận được, cấu hình email đã đúng.")
