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
from .pipeline import CameraPipeline

logger = logging.getLogger(__name__)


class SecuritySystem:
    def __init__(self, cfg: AppConfig, detector_factory=None, tracker_factory=None):
        self.cfg = cfg
        self.stopping = threading.Event()
        self.bus = EventBus()
        self.event_store = EventStore(cfg.storage.events_dir, cfg.storage.max_snapshots)
        self.settings = SettingsStore(cfg.storage.settings_file)
        self.notifier = EmailNotifier(cfg.email)
        self.alert_service = AlertService(
            self.event_store, self.settings, self.notifier, self.bus,
            default_recipient=cfg.email.default_recipient,
            email_min_interval=cfg.email.min_interval_seconds,
        )

        self.device = "n/a"
        detector_factory = detector_factory or self._default_detector
        tracker_factory = tracker_factory or self._default_tracker
        self._limit_torch_threads(len(cfg.cameras))

        self.pipelines: dict[str, CameraPipeline] = {}
        for cam in cfg.cameras:
            # Mỗi camera có model và tracker riêng: an toàn đa luồng, không camera nào phải chờ camera nào
            self.pipelines[cam.id] = CameraPipeline(
                cam, detector_factory(), tracker_factory(), self.alert_service, cfg.intrusion, cfg.stream
            )

    def _default_detector(self):
        from .vision.detector import YoloDetector

        detector = YoloDetector(self.cfg.model)
        self.device = detector.device
        return detector

    def _default_tracker(self):
        from .vision.tracker import DeepSortTracker

        return DeepSortTracker(self.cfg.tracker, use_gpu=self.device == "cuda")

    @staticmethod
    def _limit_torch_threads(n_cameras: int) -> None:
        """Chia đều lõi CPU cho các camera để chúng không tranh nhau (chỉ có tác dụng khi chạy bằng CPU)."""
        try:
            import torch

            torch.set_num_threads(max(1, (os.cpu_count() or 2) // max(1, n_cameras)))
        except ImportError:
            pass

    def start(self) -> None:
        self.alert_service.start()
        for p in self.pipelines.values():
            p.start()

    def stop(self) -> None:
        self.stopping.set()
        for p in self.pipelines.values():
            p.stop()
        self.alert_service.stop()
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
        }
