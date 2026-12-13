import base64

from security_camera.alerts.mqtt_publisher import build_payload, event_topic
from security_camera.config import MqttConfig

EVENT = {"id": 7, "camera_id": "home", "camera_name": "Nhà", "track_id": "3", "confidence": 0.81234,
         "ts": 1.0, "time": "00:00:01 01/01/1970", "notify_status": "simulated", "snapshot": "a.jpg"}


def test_topic():
    assert event_topic(MqttConfig(site_id="kv1", topic_prefix="sec"), "home") == "sec/kv1/home/event"


def test_payload_with_snapshot(tmp_path):
    img = tmp_path / "a.jpg"
    img.write_bytes(b"\xff\xd8jpeg\xff\xd9")
    p = build_payload(MqttConfig(site_id="kv1"), EVENT, img)
    assert p["site_id"] == "kv1" and p["event_id"] == 7 and p["confidence"] == 0.812
    assert base64.b64decode(p["snapshot_jpeg_b64"]) == img.read_bytes()


def test_payload_without_snapshot(tmp_path):
    p = build_payload(MqttConfig(include_snapshot=False), EVENT, tmp_path / "a.jpg")
    assert "snapshot_jpeg_b64" not in p
