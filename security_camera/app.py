"""Lắp ráp toàn bộ hệ thống từ cấu hình."""
from __future__ import annotations

import logging
import os
import threading

from .alerts.bus import EventBus
from .alerts.event_store import EventStore
from .alerts.notifier import EmailNotifier
from .alerts.service import AlertService
from .alerts.settings import SettingsStore
from .config import AppConfig
from .inference import build_workers
from .pipeline import CameraPipeline

logger = logging.getLogger(__name__)


class SecuritySystem:
    def __init__(self, cfg: AppConfig, detector_factory=None, tracker_factory=None, embedder_factory=None):
        self.cfg = cfg
        self.stopping = threading.Event()
        self.bus = EventBus()
        self.event_store = EventStore(cfg.storage.events_dir, cfg.storage.max_snapshots)
        self.settings = SettingsStore(cfg.storage.settings_file)
        self.notifier = EmailNotifier(cfg.email)

        self.mqtt = None
        if cfg.mqtt.enabled:
            from .alerts.mqtt_publisher import MqttPublisher

            self.mqtt = MqttPublisher(cfg.mqtt)

        self.alert_service = AlertService(
            self.event_store, self.settings, self.notifier, self.bus,
            default_recipient=cfg.email.default_recipient,
            email_min_interval=cfg.email.min_interval_seconds,
            mqtt=self.mqtt,
        )

        self.device = "n/a"
        detector_factory = detector_factory or self._default_detector
        tracker_factory = tracker_factory or self._default_tracker
        embedder_factory = embedder_factory or self._default_embedder

        # Camera: chỉ có phần nhẹ (đọc, vẽ, trạng thái tracker). Số lượng camera tuỳ ý theo configs/cameras.yaml
        self.pipelines: dict[str, CameraPipeline] = {
            cam.id: CameraPipeline(cam, tracker_factory(), self.alert_service, cfg.intrusion, cfg.stream)
            for cam in cfg.cameras
        }

        # Nhận dạng: chỉ `workers` luồng dùng chung cho tất cả camera, mỗi luồng 1 YOLO + 1 MobileNetV2
        inf = cfg.inference
        n_workers = max(1, min(inf.workers, len(self.pipelines) or 1))
        self._limit_torch_threads(n_workers)
        self.workers = build_workers(list(self.pipelines.values()), n_workers, detector_factory,
                                     embedder_factory, inf.fps_per_camera, inf.max_batch, self.stopping)

    def _default_detector(self):
        from .vision.detector import YoloDetector

        detector = YoloDetector(self.cfg.model)
        self.device = detector.device
        return detector

    def _default_tracker(self):
        from .vision.tracker import DeepSortTracker

        return DeepSortTracker(self.cfg.tracker)

    def _default_embedder(self):
        from .vision.detector import resolve_device
        from .vision.embedder import AppearanceEmbedder

        return AppearanceEmbedder(device=resolve_device(self.cfg.model.device))

    @staticmethod
    def _limit_torch_threads(n_workers: int) -> None:
        """Chia lõi CPU cho các luồng nhận dạng để chúng không tranh nhau (chỉ có tác dụng khi chạy bằng CPU)."""
        try:
            import torch

            torch.set_num_threads(max(1, (os.cpu_count() or 2) // n_workers))
        except ImportError:
            pass

    def start(self) -> None:
        if self.mqtt:
            self.mqtt.start()
        self.alert_service.start()
        for p in self.pipelines.values():
            p.start()
        for w in self.workers:
            w.start()

    def stop(self) -> None:
        self.stopping.set()
        for w in self.workers:
            w.join(timeout=5)
        for p in self.pipelines.values():
            p.stop()
        self.alert_service.stop()
        if self.mqtt:
            self.mqtt.stop()
        self.event_store.close()

    def info(self) -> dict:
        from . import __version__

        return {
            "version": __version__,
            "model": self.cfg.model.weights.name,
            "device": self.device,
            "imgsz": self.cfg.model.imgsz,
            "confidence": self.cfg.model.confidence,
            "email_mode": self.notifier.mode,
            "min_dwell_seconds": self.cfg.intrusion.min_dwell_seconds,
            "cooldown_seconds": self.cfg.intrusion.cooldown_seconds,
            "cameras": len(self.pipelines),
            "inference_fps_per_camera": self.cfg.inference.fps_per_camera,
            "inference_workers": [
                {
                    "name": w.name,
                    "cameras": [c.cfg.id for c in w.cameras],
                    "batch_size": w.last_batch_size,
                    "crops": w.last_crops,
                    "detect_ms": round(w.detect_ms, 1),
                    "embed_ms": round(w.embed_ms, 1),
                }
                for w in self.workers
            ],
            "mqtt": {
                "enabled": self.mqtt is not None,
                "connected": bool(self.mqtt and self.mqtt.connected),
                "broker": f"{self.cfg.mqtt.host}:{self.cfg.mqtt.port}" if self.mqtt else None,
                "site_id": self.cfg.mqtt.site_id,
                "sent": self.mqtt.sent if self.mqtt else 0,
            },
        }
