import threading

import numpy as np

from security_camera.inference import InferenceWorker, assign_cameras
from security_camera.stream.latest import Latest
from security_camera.vision.detector import Detection
from security_camera.vision.embedder import crop_people


class FakeCfg:
    def __init__(self, cid):
        self.id = cid


class FakeCamera:
    def __init__(self, cid, value=0):
        self.cfg = FakeCfg(cid)
        self.raw = Latest()
        self.value = value  # giá trị pixel để nhận ra ảnh của camera nào
        self.calls = []

    def push(self):
        self.raw.put((np.full((100, 100, 3), self.value, dtype=np.uint8), 0.0))

    def process(self, frame, detections, embeds):
        self.calls.append((detections, embeds))


class FakeDetector:
    """Trả về n người cho mỗi frame, n = giá trị pixel của frame (camera i có i người)."""

    def __init__(self):
        self.batches = []

    def detect_batch(self, frames):
        self.batches.append(len(frames))
        return [[Detection((10 * k, 10, 8, 20), 0.9, 0) for k in range(int(f[0, 0, 0]))] for f in frames]


class FakeEmbedder:
    """Vector = giá trị pixel của ảnh cắt, để kiểm tra vector có về đúng camera không."""

    def __init__(self):
        self.calls = []

    def embed(self, crops):
        self.calls.append(len(crops))
        return [np.array([c[0, 0, 0]], dtype=np.float32) for c in crops]


def worker(cams, fps=5, max_batch=8):
    return InferenceWorker(0, FakeDetector(), FakeEmbedder(), cams, fps_per_camera=fps, max_batch=max_batch,
                           stop=threading.Event())


def test_assign_cameras_round_robin():
    cams = list(range(5))
    assert assign_cameras(cams, 2) == [[0, 2, 4], [1, 3]]
    assert assign_cameras(cams, 1) == [cams]
    assert assign_cameras([0], 3) == [[0]]  # không tạo luồng rỗng


def test_one_yolo_call_and_one_embedder_call_for_all_cameras():
    cams = [FakeCamera(str(i), value=i) for i in range(4)]  # camera i có i người
    for c in cams:
        c.push()
    w = worker(cams)
    assert w.run_once(now=100.0) == 4
    assert w.detector.batches == [4]          # 4 camera, 1 lần gọi YOLO
    assert w.embedder.calls == [0 + 1 + 2 + 3]  # 6 ảnh người, 1 lần gọi MobileNetV2
    for i, cam in enumerate(cams):
        detections, embeds = cam.calls[0]
        assert len(detections) == len(embeds) == i
        assert all(e[0] == i for e in embeds)  # vector về đúng camera


def test_respects_fps_and_new_frames():
    cam = FakeCamera("a", value=1)
    cam.push()
    w = worker([cam])
    assert w.run_once(now=100.0) == 1
    cam.push()
    assert w.run_once(now=100.1) == 0   # chưa đủ 0.2s
    assert w.run_once(now=100.2) == 1
    assert w.run_once(now=100.5) == 0   # đủ thời gian nhưng không có frame mới


def test_max_batch_rotates_fairly():
    cams = [FakeCamera(str(i), value=1) for i in range(5)]
    w = worker(cams, max_batch=2)
    for _ in range(3):
        for c in cams:
            c.push()
        w.run_once(now=100.0)
    assert w.detector.batches == [2, 2, 1]
    assert all(len(c.calls) == 1 for c in cams)  # camera nào cũng được xử lý


def test_crop_people_skips_tiny_and_clips():
    frame = np.zeros((50, 50, 3), dtype=np.uint8)
    dets = [Detection((-5, -5, 20, 30), 0.9, 0), Detection((10, 10, 2, 2), 0.9, 0), Detection((45, 40, 30, 30), 0.9, 0)]
    kept, crops = crop_people(frame, dets)
    assert len(kept) == len(crops) == 2
    assert crops[0].shape == (25, 15, 3)  # bị cắt theo mép ảnh
    assert crops[1].shape == (10, 5, 3)
