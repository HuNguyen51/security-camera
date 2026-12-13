import threading

import numpy as np

from security_camera.inference import InferenceWorker, assign_cameras
from security_camera.stream.latest import Latest


class FakeCfg:
    def __init__(self, cid):
        self.id = cid


class FakeCamera:
    def __init__(self, cid):
        self.cfg = FakeCfg(cid)
        self.raw = Latest()
        self.processed = 0

    def push(self):
        self.raw.put((np.zeros((10, 10, 3), dtype=np.uint8), 0.0))

    def process(self, frame, detections):
        self.processed += 1


class FakeDetector:
    def __init__(self):
        self.batches = []

    def detect_batch(self, frames):
        self.batches.append(len(frames))
        return [[] for _ in frames]


def test_assign_cameras_round_robin():
    cams = list(range(5))
    assert assign_cameras(cams, 2) == [[0, 2, 4], [1, 3]]
    assert assign_cameras(cams, 1) == [cams]
    assert assign_cameras([0], 3) == [[0]]  # không tạo luồng rỗng


def test_all_cameras_in_one_batch():
    cams = [FakeCamera(str(i)) for i in range(3)]
    for c in cams:
        c.push()
    det = FakeDetector()
    w = InferenceWorker(0, det, cams, fps_per_camera=5, max_batch=8, stop=threading.Event())
    assert w.run_once(now=100.0) == 3
    assert det.batches == [3]  # 3 camera chỉ tốn 1 lần gọi model


def test_respects_fps_and_new_frames():
    cam = FakeCamera("a")
    cam.push()
    w = InferenceWorker(0, FakeDetector(), [cam], fps_per_camera=5)
    assert w.run_once(now=100.0) == 1
    cam.push()
    assert w.run_once(now=100.1) == 0   # chưa đủ 0.2s
    assert w.run_once(now=100.2) == 1
    assert w.run_once(now=100.5) == 0   # đủ thời gian nhưng không có frame mới


def test_max_batch_rotates_fairly():
    cams = [FakeCamera(str(i)) for i in range(5)]
    det = FakeDetector()
    w = InferenceWorker(0, det, cams, fps_per_camera=5, max_batch=2)
    t = 100.0
    for _ in range(3):
        for c in cams:
            c.push()
        w.run_once(now=t)
    assert det.batches == [2, 2, 1]
    assert all(c.processed == 1 for c in cams)  # camera nào cũng được xử lý
