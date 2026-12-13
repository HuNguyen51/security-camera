import time
from datetime import datetime

import numpy as np

from security_camera.alerts.bus import EventBus
from security_camera.alerts.event_store import EventStore
from security_camera.alerts.notifier import EmailNotifier
from security_camera.alerts.service import AlertService
from security_camera.alerts.settings import SettingsStore, validate_settings
from security_camera.config import EmailConfig

import pytest


def email_cfg(real=False):
    return EmailConfig(send_real=real, smtp_host="smtp.example.com", smtp_port=587, smtp_user="u",
                       smtp_password="p", sender="u@example.com", default_recipient="to@example.com")


def make_service(tmp_path, **settings):
    store = EventStore(tmp_path / "events", max_snapshots=3)
    s = SettingsStore(tmp_path / "alert.json")
    if settings:
        s.update(settings)
    svc = AlertService(store, s, EmailNotifier(email_cfg()), EventBus(), "to@example.com", email_min_interval=60)
    return svc, store


def frame():
    return np.zeros((120, 160, 3), dtype=np.uint8)


def test_simulated_email_by_default(tmp_path):
    svc, store = make_service(tmp_path)
    svc._handle("home", "Home", "1", 0.9, frame(), (10, 10, 50, 100), time.time())
    ev = store.list()[0]
    assert ev["notify_status"] == "simulated"
    assert store.snapshot_path(ev["snapshot"]) is not None


def test_disabled_and_throttled(tmp_path):
    svc, store = make_service(tmp_path)
    now = time.time()
    svc._handle("home", "Home", "1", 0.9, frame(), (0, 0, 10, 10), now)
    svc._handle("home", "Home", "2", 0.9, frame(), (0, 0, 10, 10), now + 5)
    assert store.list()[0]["notify_status"] == "throttled"
    svc.settings.update({"enableNotifications": False})
    svc._handle("home", "Home", "3", 0.9, frame(), (0, 0, 10, 10), now + 100)
    assert store.list()[0]["notify_status"] == "disabled"


def test_outside_schedule(tmp_path):
    svc, store = make_service(tmp_path, notifyAllDay=False, startTime="22:00", endTime="06:00")
    noon = datetime.now().replace(hour=12, minute=0).timestamp()
    svc._handle("home", "Home", "1", 0.9, frame(), (0, 0, 10, 10), noon)
    assert store.list()[0]["notify_status"] == "outside_schedule"


def test_snapshot_pruning(tmp_path):
    svc, store = make_service(tmp_path, enableNotifications=False)
    for i in range(5):
        svc._handle("home", "Home", str(i), 0.9, frame(), (0, 0, 10, 10), time.time() + i)
        time.sleep(0.01)
    assert len(list(store.snapshot_dir.glob("*.jpg"))) == 3
    assert len(store.list()) == 5  # lịch sử vẫn đủ


def test_snapshot_path_blocks_traversal(tmp_path):
    _, store = make_service(tmp_path)
    assert store.snapshot_path("../alert.json") is None


def test_validate_settings():
    with pytest.raises(ValueError):
        validate_settings({"startTime": "25:99"})
    with pytest.raises(ValueError):
        validate_settings({"email": "not-an-email"})
    with pytest.raises(ValueError):
        validate_settings({"enableNotifications": "yes"})
    assert validate_settings({"email": " a@b.co "})["email"] == "a@b.co"


def test_real_mode_without_password_fails_safely():
    cfg = email_cfg(real=True)
    cfg.smtp_password = ""
    assert EmailNotifier(cfg).send("to@example.com", "s", "b") == "failed"


def test_no_recipient():
    assert EmailNotifier(email_cfg()).send("", "s", "b") == "simulated"  # giả lập vẫn ghi "đã gửi"
    assert EmailNotifier(email_cfg(real=True)).send("", "s", "b") == "no_recipient"
