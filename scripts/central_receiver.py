"""Chương trình chạy ở MÁY TRUNG TÂM: nhận sự kiện từ các máy edge qua MQTT và lưu lại.

    python scripts/central_receiver.py --host 127.0.0.1 --out central_data

Lưu vào <out>/<site_id>/<camera_id>/ ảnh JPEG của từng sự kiện, và ghi mọi sự kiện vào <out>/events.jsonl.
Đây là bản tối giản để minh hoạ; hệ thống thật thường ghi vào database và hiển thị trên dashboard trung tâm.
"""
from __future__ import annotations

import argparse
import base64
import json
import logging
import os
import re
import sys
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s | central | %(message)s", datefmt="%H:%M:%S")
logger = logging.getLogger("central")

SAFE = re.compile(r"[^A-Za-z0-9_.-]")


def safe(name: str) -> str:
    return SAFE.sub("_", str(name))[:80] or "_"


def main() -> None:
    parser = argparse.ArgumentParser(description="Máy trung tâm nhận sự kiện qua MQTT")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--prefix", default="security")
    parser.add_argument("--out", default="central_data")
    args = parser.parse_args()

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            logger.error("Kết nối bị từ chối: %s", reason_code)
            return
        client.subscribe(f"{args.prefix}/+/+/event", qos=1)
        client.subscribe(f"{args.prefix}/+/status", qos=1)
        logger.info("Đã kết nối %s:%d, đang chờ sự kiện...", args.host, args.port)

    def on_message(client, userdata, msg):
        parts = msg.topic.split("/")
        if parts[-1] == "status":
            logger.info("Máy edge %s: %s", parts[1], msg.payload.decode(errors="replace"))
            return
        try:
            event = json.loads(msg.payload)
        except json.JSONDecodeError:
            logger.warning("Bỏ qua tin nhắn không phải JSON trên %s", msg.topic)
            return
        image_b64 = event.pop("snapshot_jpeg_b64", None)
        folder = out / safe(event.get("site_id")) / safe(event.get("camera_id"))
        folder.mkdir(parents=True, exist_ok=True)
        if image_b64:
            name = safe(event.get("snapshot_name") or f"event_{event.get('event_id')}.jpg")
            (folder / name).write_bytes(base64.b64decode(image_b64))
            event["central_snapshot"] = str(folder / name)
        with open(out / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        logger.info("XÂM NHẬP | %s | %s | ID %s | %s | ảnh: %s", event.get("site_id"), event.get("camera_name"),
                    event.get("track_id"), event.get("time"), "có" if image_b64 else "không")

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="central-receiver")
    if os.getenv("MQTT_USERNAME"):
        client.username_pw_set(os.getenv("MQTT_USERNAME"), os.getenv("MQTT_PASSWORD", ""))
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(args.host, args.port, keepalive=30)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
