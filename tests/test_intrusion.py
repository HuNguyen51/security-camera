from security_camera.intrusion import IntrusionMonitor, foot_point
from security_camera.vision.tracker import TrackedObject
from security_camera.zones import Zone

ZONE = Zone("z", [(0, 0), (100, 0), (100, 100), (0, 100)])


def person(tid, ltrb):
    return TrackedObject(track_id=tid, ltrb=ltrb, confidence=0.9, class_id=0)


INSIDE = (40, 20, 60, 90)      # chân ở (50, 90): trong vùng
OUTSIDE = (40, 120, 60, 200)   # chân ở (50, 200): ngoài vùng
TOUCHING = (90, 0, 150, 150)   # góc box chạm vùng nhưng chân ở ngoài


def make(dwell=1.0, cooldown=10.0):
    return IntrusionMonitor(ZONE.contains, min_dwell_seconds=dwell, cooldown_seconds=cooldown,
                            forget_after_seconds=5.0)


def test_foot_point():
    assert foot_point((10, 10, 30, 50)) == (20.0, 50.0)


def test_needs_dwell_time():
    m = make(dwell=1.0)
    assert m.update([person("1", INSIDE)], 0.0).new_alerts == []
    assert m.update([person("1", INSIDE)], 0.5).new_alerts == []
    assert [t.track_id for t in m.update([person("1", INSIDE)], 1.0).new_alerts] == ["1"]


def test_cooldown_prevents_spam():
    m = make(dwell=0.0, cooldown=10.0)
    assert len(m.update([person("1", INSIDE)], 0.0).new_alerts) == 1
    for t in (1.0, 5.0, 9.9):
        assert m.update([person("1", INSIDE)], t).new_alerts == []
    assert len(m.update([person("1", INSIDE)], 10.0).new_alerts) == 1


def test_leaving_resets_dwell():
    m = make(dwell=1.0)
    m.update([person("1", INSIDE)], 0.0)
    m.update([person("1", OUTSIDE)], 0.8)
    assert m.update([person("1", INSIDE)], 1.2).new_alerts == []  # vừa vào lại, chưa đủ 1s


def test_box_touching_zone_is_not_intrusion():
    m = make(dwell=0.0)
    res = m.update([person("1", TOUCHING)], 0.0)
    assert res.inside_ids == set() and res.new_alerts == []


def test_forget_old_tracks():
    m = make(dwell=0.0)
    m.update([person("1", INSIDE)], 0.0)
    m.update([], 10.0)
    assert "1" not in m._states
