"""Chạy hệ thống camera an ninh.

    python main.py              # chạy server (camera phải đang phát sẵn)
    python main.py --simulate   # tự bật thêm camera giả lập từ video trong data/videos
"""
from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import time

from werkzeug.serving import make_server

from security_camera.app import SecuritySystem
from security_camera.config import PROJECT_ROOT, load_config
from security_camera.logging_setup import setup_logging
from security_camera.web.api import create_app

logger = logging.getLogger("main")


def main() -> None:
    parser = argparse.ArgumentParser(description="Hệ thống camera an ninh phát hiện xâm nhập")
    parser.add_argument("--simulate", action="store_true", help="bật camera giả lập trong tiến trình riêng")
    args = parser.parse_args()

    setup_logging()
    cfg = load_config()

    simulator = None
    if args.simulate:
        simulator = subprocess.Popen([sys.executable, str(PROJECT_ROOT / "scripts" / "simulate_cameras.py")])
        time.sleep(1.5)  # cho camera giả lập kịp mở cổng

    system = SecuritySystem(cfg)
    system.start()

    server = make_server(cfg.host, cfg.port, create_app(system), threaded=True)
    logger.info("Email: %s | Thiết bị: %s", "GỬI THẬT" if cfg.email.send_real else "giả lập", system.device)
    logger.info("Mở dashboard tại http://%s:%d  (Ctrl+C để dừng)", cfg.host, cfg.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Đang dừng...")
    finally:
        system.stop()
        server.server_close()
        if simulator:
            simulator.terminate()
            simulator.wait(timeout=5)


if __name__ == "__main__":
    main()
