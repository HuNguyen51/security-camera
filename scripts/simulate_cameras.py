"""Camera giả lập: phát video trong data/videos thành luồng MJPEG qua HTTP, giống một camera IP thật.

    python scripts/simulate_cameras.py

Đọc khối "simulator" của từng camera trong configs/cameras.yaml, mỗi camera một cổng riêng
(mặc định home: 3001, church: 3002). Video được phát đúng tốc độ gốc và lặp lại khi hết.
"""
from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from pathlib import Path

import cv2
from flask import Flask, Response
from werkzeug.serving import make_server

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from security_camera.config import load_cameras  # noqa: E402
from security_camera.stream.latest import Latest  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | simulator | %(message)s",
                    datefmt="%H:%M:%S")
logging.getLogger("werkzeug").setLevel(logging.WARNING)
logger = logging.getLogger("simulator")


class VideoCamera:
    def __init__(self, cam_id: str, video: Path, start_seconds: float = 0.0):
        self.cam_id = cam_id
        self.video = video
        self.start_seconds = start_seconds
        self.frames: Latest[bytes] = Latest()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._play, name=f"sim-{cam_id}", daemon=True)

    def start(self) -> None:
        if not self.video.exists():
            raise FileNotFoundError(f"Không tìm thấy video {self.video}")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _play(self) -> None:
        cap = cv2.VideoCapture(str(self.video))
        fps = cap.get(cv2.CAP_PROP_FPS) or 25
        if self.start_seconds:
            cap.set(cv2.CAP_PROP_POS_MSEC, self.start_seconds * 1000)
        interval = 1.0 / min(max(fps, 1), 60)
        logger.info("Camera %s: phát %s ở %.0f fps", self.cam_id, self.video.name, fps)
        next_time = time.monotonic()
        while not self._stop.is_set():
            ok, frame = cap.read()
            if not ok:  # hết video thì quay lại đầu
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            cv2.putText(frame, time.strftime("%Y-%m-%d %H:%M:%S"), (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                        (0, 255, 0), 2)
            ok, jpg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if ok:
                self.frames.put(jpg.tobytes())
            # giữ đúng nhịp fps gốc (không chạy vòng lặp bận)
            next_time += interval
            delay = next_time - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:
                next_time = time.monotonic()
        cap.release()


def make_app(camera: VideoCamera) -> Flask:
    app = Flask(f"sim-{camera.cam_id}")

    @app.get("/video_feed")
    def video_feed():
        def generate():
            version = 0
            while True:
                version, jpg = camera.frames.wait_newer(version, timeout=2.0)
                if jpg is not None:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"

        return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Camera giả lập từ file video")
    parser.add_argument("--cameras", default="configs/cameras.yaml", help="file danh sách camera")
    args = parser.parse_args()

    servers, cameras = [], []
    for cam in load_cameras(args.cameras):
        sim = cam.simulator
        if not sim:
            continue
        camera = VideoCamera(cam.id, Path(sim["video"]), float(sim.get("start_seconds", 0)))
        camera.start()
        server = make_server("127.0.0.1", int(sim["port"]), make_app(camera), threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        logger.info("Camera giả lập %s: http://127.0.0.1:%s/video_feed", cam.id, sim["port"])
        servers.append(server)
        cameras.append(camera)
    if not servers:
        logger.error("Không có camera nào có khối 'simulator' trong configs/cameras.yaml")
        return
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for c in cameras:
            c.stop()
        for s in servers:
            s.shutdown()


if __name__ == "__main__":
    main()
