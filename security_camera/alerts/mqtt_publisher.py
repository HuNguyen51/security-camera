"""Gửi sự kiện xâm nhập từ máy edge về trung tâm qua MQTT.

Topic:
    <prefix>/<site_id>/<camera_id>/event   JSON của sự kiện (kèm ảnh JPEG base64 nếu bật include_snapshot)
    <prefix>/<site_id>/status              "online" / "offline" (retained; "offline" do broker tự gửi khi mất kết nối)

Chỉ gửi sự kiện và ảnh chụp, KHÔNG gửi video, nên băng thông rất nhỏ.
Mất kết nối broker không làm dừng hệ thống: paho tự kết nối lại, tin nhắn QoS 1 được giữ lại và gửi bù.
"""
from __future__ import annotations

import base64
import json
import logging
from pathlib import Path

from ..config import MqttConfig

logger = logging.getLogger(__name__)


def event_topic(cfg: MqttConfig, camera_id: str) -> str:
    return f"{cfg.topic_prefix}/{cfg.site_id}/{camera_id}/event"


def status_topic(cfg: MqttConfig) -> str:
    return f"{cfg.topic_prefix}/{cfg.site_id}/status"


def build_payload(cfg: MqttConfig, event: dict, snapshot: Path | None) -> dict:
    payload = {
        "site_id": cfg.site_id,
        "event_id": event["id"],
        "camera_id": event["camera_id"],
        "camera_name": event["camera_name"],
        "track_id": event["track_id"],
        "confidence": round(float(event["confidence"]), 3),
        "ts": event["ts"],
        "time": event["time"],
        "notify_status": event["notify_status"],
        "snapshot_name": event.get("snapshot"),
    }
    if cfg.include_snapshot and snapshot and Path(snapshot).is_file():
        payload["snapshot_jpeg_b64"] = base64.b64encode(Path(snapshot).read_bytes()).decode("ascii")
    return payload


class MqttPublisher:
    def __init__(self, cfg: MqttConfig):
        import paho.mqtt.client as mqtt

        self.cfg = cfg
        self.connected = False
        self.sent = 0
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"edge-{cfg.site_id}")
        if cfg.username:
            self._client.username_pw_set(cfg.username, cfg.password)
        self._client.will_set(status_topic(cfg), "offline", qos=1, retain=True)
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.reconnect_delay_set(min_delay=1, max_delay=30)

    def start(self) -> None:
        logger.info("MQTT: kết nối tới %s:%d (site %s)", self.cfg.host, self.cfg.port, self.cfg.site_id)
        self._client.connect_async(self.cfg.host, self.cfg.port, keepalive=30)
        self._client.loop_start()

    def stop(self) -> None:
        try:
            if self.connected:
                self._client.publish(status_topic(self.cfg), "offline", qos=1, retain=True).wait_for_publish(2)
            self._client.disconnect()
        finally:
            self._client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            logger.error("MQTT: kết nối bị từ chối: %s", reason_code)
            return
        self.connected = True
        logger.info("MQTT: đã kết nối broker")
        client.publish(status_topic(self.cfg), "online", qos=1, retain=True)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        if self.connected:
            logger.warning("MQTT: mất kết nối (%s), đang thử lại...", reason_code)
        self.connected = False

    def publish_event(self, event: dict, snapshot: Path | None) -> None:
        payload = build_payload(self.cfg, event, snapshot)
        self._client.publish(event_topic(self.cfg, event["camera_id"]), json.dumps(payload, ensure_ascii=False),
                             qos=self.cfg.qos)
        self.sent += 1
