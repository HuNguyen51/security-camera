"""Phần xử lý riêng của một camera (nhẹ, không chạy model AI).

Mỗi camera có 2 luồng nhẹ, nối với nhau bằng ô nhớ "khung hình mới nhất" (không có hàng đợi tồn đọng):

    reader  -> raw frame (tốc độ camera, ví dụ 30 fps)
    render  -> vẽ kết quả nhận dạng mới nhất lên MỌI frame gốc rồi nén JPEG để gửi lên giao diện (MJPEG)

Việc nặng KHÔNG nằm ở đây mà ở security_camera/inference.py: một vài luồng nhận dạng dùng chung lấy frame
mới nhất của nhiều camera, chạy YOLO (phát hiện người) và MobileNetV2 (đặc trưng ngoại hình) theo lô ở tần suất
thấp (mặc định 5 fps/camera), rồi gọi `process()` của từng camera để theo dõi (DeepSORT), kiểm tra vùng cấm
và báo động.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from .alerts.service import AlertService
from .config import CameraConfig, IntrusionConfig, StreamConfig
from .intrusion import IntrusionMonitor, foot_point
from .stream.latest import Latest
from .stream.reader import FrameReader
from .vision.tracker import TrackedObject
from .zones import ZoneStore

logger = logging.getLogger(__name__)

STALE_RESULT_SECONDS = 1.5  # quá thời gian này mà chưa có kết quả mới thì không vẽ box cũ nữa


class FpsMeter:
    def __init__(self, alpha: float = 0.1):
        self.alpha = alpha
        self.value = 0.0
        self._last: float | None = None

    def tick(self, now: float) -> None:
        if self._last is not None and now > self._last:
            inst = 1.0 / (now - self._last)
            self.value = inst if self.value == 0 else (1 - self.alpha) * self.value + self.alpha * inst
        self._last = now

    def read(self, now: float) -> float:
        if self._last is None or now - self._last > 2.0:
            return 0.0
        return round(self.value, 1)


@dataclass
class InferenceResult:
    tracks: list[TrackedObject] = field(default_factory=list)
    inside_ids: set[str] = field(default_factory=set)
    timestamp: float = 0.0


class CameraPipeline:
    def __init__(self, cfg: CameraConfig, tracker, alert_service: AlertService,
                 intrusion_cfg: IntrusionConfig, stream_cfg: StreamConfig):
        self.cfg = cfg
        self.tracker = tracker  # mỗi camera một tracker riêng (nhẹ), chỉ được gọi từ đúng 1 luồng nhận dạng
        self.alerts = alert_service
        self.stream_cfg = stream_cfg
        self.zones = ZoneStore(cfg.zones_file)
        self.monitor = IntrusionMonitor(
            self.zones.contains,
            min_dwell_seconds=intrusion_cfg.min_dwell_seconds,
            cooldown_seconds=intrusion_cfg.cooldown_seconds,
            forget_after_seconds=intrusion_cfg.forget_after_seconds,
        )

        self.raw: Latest[tuple[np.ndarray, float]] = Latest()
        self.result: Latest[InferenceResult] = Latest()
        self.output: Latest[bytes] = Latest()  # JPEG đã vẽ kết quả

        self.status = "starting"
        self.last_error: str | None = None
        self.frame_size: tuple[int, int] | None = None  # (width, height)
        self._fps_in, self._fps_infer, self._fps_out = FpsMeter(), FpsMeter(), FpsMeter()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    # ---------- vòng đời ----------
    def start(self) -> None:
        reader = FrameReader(self.cfg.id, self.cfg.source, self._on_frame, self._on_status, self._stop)
        self._threads = [
            reader,
            threading.Thread(target=self._render_loop, name=f"render-{self.cfg.id}", daemon=True),
        ]
        for t in self._threads:
            t.start()
        logger.info("Đã khởi động camera %s (%s), vùng cấm: %s", self.cfg.id, self.cfg.source,
                    "toàn khung hình" if self.zones.full_frame else f"{len(self.zones.zones)} vùng tự vẽ")

    def stop(self) -> None:
        self._stop.set()
        for t in self._threads:
            t.join(timeout=3)

    # ---------- luồng 1: đọc ----------
    def _on_frame(self, frame: np.ndarray) -> None:
        now = time.time()
        self._fps_in.tick(now)
        self.frame_size = (frame.shape[1], frame.shape[0])
        self.raw.put((frame, now))

    def _on_status(self, status: str, error: str | None) -> None:
        self.status, self.last_error = status, error

    # ---------- gọi từ luồng nhận dạng dùng chung ----------
    def process(self, frame: np.ndarray, detections, embeds) -> None:
        """Theo dõi + kiểm tra vùng cấm + báo động cho một frame đã có kết quả YOLO và vector ngoại hình."""
        tracks = self.tracker.update(detections, embeds, frame)
        now = time.time()
        res = self.monitor.update(tracks, now)
        for track in res.new_alerts:
            self.alerts.report(self.cfg.id, self.cfg.name, track.track_id, track.confidence, frame, track.ltrb)
        self.result.put(InferenceResult(tracks, res.inside_ids, now))
        self._fps_infer.tick(now)

    # ---------- luồng 2: vẽ + nén ----------
    def _render_loop(self) -> None:
        version = 0
        min_interval = 1.0 / max(1.0, self.stream_cfg.max_output_fps)
        params = [int(cv2.IMWRITE_JPEG_QUALITY), int(self.stream_cfg.jpeg_quality)]
        last_sent = 0.0
        while not self._stop.is_set():
            version, item = self.raw.wait_newer(version, timeout=0.5)
            if item is None:
                continue
            now = time.time()
            if now - last_sent < min_interval:
                continue
            frame, _ = item
            ok, jpg = cv2.imencode(".jpg", self._draw(frame.copy(), now), params)
            if ok:
                self.output.put(jpg.tobytes())
                last_sent = now
                self._fps_out.tick(now)

    def _draw(self, image: np.ndarray, now: float) -> np.ndarray:
        _, res = self.result.get()
        if res is None or now - res.timestamp > STALE_RESULT_SECONDS:
            res = InferenceResult()
        alarm = bool(res.inside_ids)

        color = (0, 0, 255) if alarm else (0, 200, 255)
        if self.zones.full_frame:
            # Toàn khung hình là vùng cấm: vẽ viền quanh khung hình
            h, w = image.shape[:2]
            cv2.rectangle(image, (1, 1), (w - 2, h - 2), color, 3)
        else:
            overlay = image.copy()
            for zone in self.zones.active_zones:
                pts = np.asarray(zone.points, dtype=np.int32)
                cv2.fillPoly(overlay, [pts], color)
                cv2.polylines(image, [pts], True, color, 2)
            cv2.addWeighted(overlay, 0.18, image, 0.82, 0, image)

        for t in res.tracks:
            inside = t.track_id in res.inside_ids
            color = (0, 0, 255) if inside else (80, 220, 80)
            l, top, r, b = t.ltrb
            cv2.rectangle(image, (l, top), (r, b), color, 2)
            cv2.putText(image, f"ID {t.track_id}", (l, max(15, top - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
            fx, fy = foot_point(t.ltrb)
            cv2.circle(image, (int(fx), int(fy)), 4, color, -1)

        if alarm:
            h = image.shape[0]
            cv2.rectangle(image, (0, h - 32), (image.shape[1], h), (0, 0, 200), -1)
            cv2.putText(image, f"CANH BAO: {len(res.inside_ids)} nguoi trong vung cam", (10, h - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        return image

    # ---------- dành cho API ----------
    def raw_jpeg(self) -> bytes | None:
        _, item = self.raw.get()
        if item is None:
            return None
        ok, jpg = cv2.imencode(".jpg", item[0], [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return jpg.tobytes() if ok else None

    def info(self) -> dict:
        now = time.time()
        _, res = self.result.get()
        fresh = res is not None and now - res.timestamp <= STALE_RESULT_SECONDS
        return {
            "id": self.cfg.id,
            "name": self.cfg.name,
            "status": self.status,
            "error": self.last_error,
            "frame_size": self.frame_size,
            "zones": len(self.zones.zones),
            "zone_mode": self.zones.mode,
            "full_frame": self.zones.full_frame,
            "fps_input": self._fps_in.read(now),
            "fps_inference": self._fps_infer.read(now),
            "fps_output": self._fps_out.read(now),
            "object_count": len(res.tracks) if fresh else 0,
            "inside_count": len(res.inside_ids) if fresh else 0,
        }
