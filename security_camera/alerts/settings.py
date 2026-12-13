"""Cài đặt cảnh báo do người dùng chỉnh trên giao diện (lưu ở data/settings/alert.json)."""
from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path

from ..schedule import parse_hhmm

DEFAULT_SETTINGS = {
    "enableNotifications": True,   # bật/tắt gửi thông báo
    "notifyAllDay": True,          # gửi cả ngày, bỏ qua khung giờ
    "startTime": "22:00",          # khung giờ gửi cảnh báo (hỗ trợ qua đêm)
    "endTime": "06:00",
    "email": "",                   # email nhận cảnh báo, để trống thì dùng ALERT_EMAIL_TO trong .env
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_settings(data: dict) -> dict:
    """Trả về bản cài đặt đã kiểm tra. Báo ValueError nếu dữ liệu sai."""
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu cài đặt phải là một object JSON")
    clean = dict(DEFAULT_SETTINGS)
    for key in ("enableNotifications", "notifyAllDay"):
        if key in data:
            if not isinstance(data[key], bool):
                raise ValueError(f"{key} phải là true/false")
            clean[key] = data[key]
    for key in ("startTime", "endTime"):
        if key in data:
            try:
                parse_hhmm(str(data[key]))
            except (ValueError, TypeError):
                raise ValueError(f"{key} phải có dạng HH:MM") from None
            clean[key] = str(data[key]).strip()
    if "email" in data:
        email = str(data["email"] or "").strip()
        if email and not _EMAIL_RE.match(email):
            raise ValueError("Email không hợp lệ")
        clean["email"] = email
    return clean


class SettingsStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()
        self._data = self._load()

    def _load(self) -> dict:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return validate_settings(json.load(f))
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            return dict(DEFAULT_SETTINGS)

    def get(self) -> dict:
        with self._lock:
            return dict(self._data)

    def update(self, data: dict) -> dict:
        merged = validate_settings({**self.get(), **data})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)
        with self._lock:
            self._data = merged
        return dict(merged)
