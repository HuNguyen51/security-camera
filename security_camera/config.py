"""Đọc cấu hình từ configs/*.yaml và biến môi trường (.env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _resolve(path: str | Path) -> Path:
    """Đường dẫn tương đối được tính từ thư mục gốc dự án, nên chạy từ đâu cũng được."""
    p = Path(path)
    return p if p.is_absolute() else PROJECT_ROOT / p


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class ModelConfig:
    weights: Path
    device: str = "auto"
    imgsz: int = 640
    confidence: float = 0.4
    iou: float = 0.5
    classes: list[str] = field(default_factory=lambda: ["person"])


@dataclass
class InferenceConfig:
    workers: int = 1             # số luồng nhận dạng dùng chung, mỗi luồng 1 model
    fps_per_camera: float = 5.0  # số lần nhận dạng mỗi giây cho mỗi camera
    max_batch: int = 8           # số frame tối đa trong một lần gọi model


@dataclass
class MqttConfig:
    enabled: bool = False
    host: str = "127.0.0.1"
    port: int = 1883
    site_id: str = "site-1"          # tên máy edge / khu vực
    topic_prefix: str = "security"
    include_snapshot: bool = True
    qos: int = 1
    username: str = ""
    password: str = ""


@dataclass
class TrackerConfig:
    max_age: int = 30
    n_init: int = 3


@dataclass
class IntrusionConfig:
    min_dwell_seconds: float = 1.0
    cooldown_seconds: float = 30.0
    forget_after_seconds: float = 5.0


@dataclass
class StorageConfig:
    events_dir: Path
    settings_file: Path
    max_snapshots: int = 500


@dataclass
class StreamConfig:
    max_output_fps: float = 20.0
    jpeg_quality: int = 75


@dataclass
class EmailConfig:
    send_real: bool
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    sender: str
    default_recipient: str
    min_interval_seconds: float = 60.0


@dataclass
class CameraConfig:
    id: str
    name: str
    source: Any
    zones_file: Path
    simulator: dict | None = None


@dataclass
class AppConfig:
    host: str
    port: int
    model: ModelConfig
    inference: InferenceConfig
    tracker: TrackerConfig
    intrusion: IntrusionConfig
    storage: StorageConfig
    stream: StreamConfig
    email: EmailConfig
    mqtt: MqttConfig
    cameras: list[CameraConfig]


def _load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_cameras(path: str | Path = "configs/cameras.yaml") -> list[CameraConfig]:
    data = _load_yaml(_resolve(path))
    cameras = []
    for item in data.get("cameras", []):
        sim = item.get("simulator")
        if sim and "video" in sim:
            sim = {**sim, "video": _resolve(sim["video"])}
        cameras.append(
            CameraConfig(
                id=str(item["id"]),
                name=item.get("name", item["id"]),
                source=item["source"],
                zones_file=_resolve(item.get("zones_file", f"data/roi/{item['id']}/zones.json")),
                simulator=sim,
            )
        )
    ids = [c.id for c in cameras]
    if len(ids) != len(set(ids)):
        raise ValueError("configs/cameras.yaml: id của camera bị trùng")
    return cameras


def load_config(
    app_path: str | Path = "configs/app.yaml",
    cameras_path: str | Path = "configs/cameras.yaml",
    env_file: str | Path = ".env",
) -> AppConfig:
    load_dotenv(_resolve(env_file))
    raw = _load_yaml(_resolve(app_path))

    server = raw.get("server", {})
    model = raw.get("model", {})
    storage = raw.get("storage", {})
    alerts = raw.get("alerts", {})

    smtp_user = os.getenv("SMTP_USER", "")
    return AppConfig(
        host=server.get("host", "127.0.0.1"),
        port=int(server.get("port", 5000)),
        model=ModelConfig(
            weights=_resolve(model.get("weights", "models/yolo11n.pt")),
            device=str(model.get("device", "auto")),
            imgsz=int(model.get("imgsz", 640)),
            confidence=float(model.get("confidence", 0.4)),
            iou=float(model.get("iou", 0.5)),
            classes=list(model.get("classes", ["person"])),
        ),
        inference=InferenceConfig(**raw.get("inference", {})),
        tracker=TrackerConfig(**raw.get("tracker", {})),
        intrusion=IntrusionConfig(**raw.get("intrusion", {})),
        storage=StorageConfig(
            events_dir=_resolve(storage.get("events_dir", "data/events")),
            settings_file=_resolve(storage.get("settings_file", "data/settings/alert.json")),
            max_snapshots=int(storage.get("max_snapshots", 500)),
        ),
        stream=StreamConfig(**raw.get("stream", {})),
        email=EmailConfig(
            send_real=_env_bool("EMAIL_SEND_REAL", False),
            smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=smtp_user,
            smtp_password=os.getenv("SMTP_PASSWORD", ""),
            sender=os.getenv("EMAIL_FROM", smtp_user),
            default_recipient=os.getenv("ALERT_EMAIL_TO", ""),
            min_interval_seconds=float(alerts.get("email_min_interval_seconds", 60)),
        ),
        mqtt=MqttConfig(
            **raw.get("mqtt", {}),
            username=os.getenv("MQTT_USERNAME", ""),
            password=os.getenv("MQTT_PASSWORD", ""),
        ),
        cameras=load_cameras(cameras_path),
    )
