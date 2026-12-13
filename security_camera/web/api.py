"""REST API + luồng video MJPEG + Server-Sent Events cho dashboard."""
from __future__ import annotations

import json
import queue
import time
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_file, send_from_directory

from ..zones import parse_mode, parse_zones

WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def create_app(system) -> Flask:
    """`system` là đối tượng SecuritySystem (xem security_camera/app.py)."""
    app = Flask(__name__, static_folder=None)

    def get_pipeline(camera_id: str):
        pipeline = system.pipelines.get(camera_id)
        if pipeline is None:
            abort(404, description=f"Không có camera '{camera_id}'")
        return pipeline

    @app.errorhandler(404)
    @app.errorhandler(400)
    def _error(err):
        if request.path.startswith("/api/"):
            return jsonify({"error": getattr(err, "description", str(err))}), err.code
        return err

    # ---------- camera ----------
    @app.get("/api/cameras")
    def cameras():
        today = system.event_store.count_today()
        return jsonify([{**p.info(), "alerts_today": today.get(cid, 0)} for cid, p in system.pipelines.items()])

    @app.get("/api/cameras/<camera_id>/stream")
    def camera_stream(camera_id):
        pipeline = get_pipeline(camera_id)

        def generate():
            version = 0
            while not system.stopping.is_set():
                version, jpg = pipeline.output.wait_newer(version, timeout=1.0)
                if jpg is None:
                    continue
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpg)).encode() + \
                    b"\r\n\r\n" + jpg + b"\r\n"

        return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame",
                        headers={"Cache-Control": "no-cache"})

    @app.get("/api/cameras/<camera_id>/snapshot")
    def camera_snapshot(camera_id):
        jpg = get_pipeline(camera_id).raw_jpeg()
        if jpg is None:
            abort(404, description="Camera chưa có hình ảnh")
        return Response(jpg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/cameras/<camera_id>/zones")
    def get_zones(camera_id):
        pipeline = get_pipeline(camera_id)
        return jsonify({**pipeline.zones.to_dict(), "frame_size": pipeline.frame_size})

    @app.put("/api/cameras/<camera_id>/zones")
    def put_zones(camera_id):
        pipeline = get_pipeline(camera_id)
        data = request.get_json(force=True, silent=True)
        try:
            zones = parse_zones(data)
            pipeline.zones.replace(zones, parse_mode(data, zones))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return jsonify({**pipeline.zones.to_dict(), "frame_size": pipeline.frame_size})

    # ---------- sự kiện ----------
    @app.get("/api/events")
    def events():
        limit = request.args.get("limit", 50, type=int)
        return jsonify(system.event_store.list(limit=limit, camera_id=request.args.get("camera")))

    @app.get("/api/snapshots/<path:name>")
    def snapshot(name):
        path = system.event_store.snapshot_path(name)
        if path is None:
            abort(404, description="Không tìm thấy ảnh")
        return send_file(path, mimetype="image/jpeg")

    @app.get("/api/stream")
    def sse():
        """Đẩy sự kiện xâm nhập và thông số camera tới trình duyệt theo thời gian thực."""
        sub = system.bus.subscribe()

        def generate():
            try:
                last_stats = 0.0
                while not system.stopping.is_set():
                    now = time.time()
                    if now - last_stats >= 1.0:
                        today = system.event_store.count_today()
                        stats = [{**p.info(), "alerts_today": today.get(cid, 0)}
                                 for cid, p in system.pipelines.items()]
                        yield f"event: stats\ndata: {json.dumps(stats, ensure_ascii=False)}\n\n"
                        last_stats = now
                    try:
                        kind, data = sub.get(timeout=0.5)
                        yield f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                    except queue.Empty:
                        pass
            finally:
                system.bus.unsubscribe(sub)

        return Response(generate(), mimetype="text/event-stream",
                        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # ---------- cài đặt ----------
    @app.get("/api/settings/alert")
    def get_settings():
        return jsonify(system.settings.get())

    @app.put("/api/settings/alert")
    def put_settings():
        try:
            return jsonify(system.settings.update(request.get_json(force=True, silent=True) or {}))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

    @app.post("/api/settings/alert/test")
    def test_email():
        status = system.alert_service.send_test()
        return jsonify({"status": status, "mode": system.notifier.mode})

    @app.get("/api/system")
    def system_info():
        return jsonify(system.info())

    # ---------- giao diện đã build (web/dist) ----------
    @app.get("/")
    @app.get("/<path:path>")
    def frontend(path="index.html"):
        if path.startswith("api/"):
            abort(404)
        if not WEB_DIST.exists():
            return ("Chưa build giao diện. Chạy: cd web && npm install && npm run build "
                    "(hoặc npm run dev rồi mở http://localhost:5173)"), 200
        target = WEB_DIST / path
        if target.is_file():
            return send_from_directory(WEB_DIST, path)
        return send_from_directory(WEB_DIST, "index.html")

    return app
