import pytest

import json

from security_camera.zones import MODE_FULL_FRAME, MODE_ZONES, Zone, ZoneStore, parse_zones

SQUARE = [(0, 0), (100, 0), (100, 100), (0, 100)]


def test_contains():
    z = Zone("a", SQUARE)
    assert z.contains((50, 50))
    assert z.contains((100, 50))  # trên cạnh vẫn tính là trong
    assert not z.contains((150, 50))


def test_parse_rejects_bad_data():
    with pytest.raises(ValueError):
        parse_zones({"zones": [{"points": [[0, 0], [1, 1]]}]})
    with pytest.raises(ValueError):
        parse_zones({"zones": [{"points": [["a", 0], [1, 1], [2, 2]]}]})
    with pytest.raises(ValueError):
        parse_zones([])


def test_default_is_full_frame(tmp_path):
    store = ZoneStore(tmp_path / "missing.json")
    assert store.mode == MODE_FULL_FRAME and store.full_frame
    assert store.contains((5000, 5000))


def test_zones_mode_roundtrip(tmp_path):
    path = tmp_path / "zones.json"
    store = ZoneStore(path)
    store.replace(parse_zones({"zones": [{"name": "A", "points": SQUARE}]}), MODE_ZONES)
    assert not store.full_frame
    assert store.contains((10, 10)) and not store.contains((500, 500))
    again = ZoneStore(path)  # đọc lại từ file
    assert again.mode == MODE_ZONES and again.contains((10, 10)) and not again.contains((500, 500))


def test_full_frame_mode_keeps_drawn_zones(tmp_path):
    store = ZoneStore(tmp_path / "zones.json")
    store.replace(parse_zones({"zones": [{"name": "A", "points": SQUARE}]}), MODE_FULL_FRAME)
    assert store.contains((500, 500))      # toàn khung hình đang có hiệu lực
    assert len(store.zones) == 1           # nhưng vùng đã vẽ vẫn được giữ lại
    assert store.active_zones == []


def test_zones_mode_without_zones_falls_back_to_full_frame(tmp_path):
    store = ZoneStore(tmp_path / "zones.json")
    store.replace([], MODE_ZONES)
    assert store.full_frame and store.contains((500, 500))


def test_legacy_file_without_mode(tmp_path):
    path = tmp_path / "zones.json"
    path.write_text(json.dumps({"zones": [{"points": SQUARE}]}))
    assert ZoneStore(path).mode == MODE_ZONES
    path.write_text(json.dumps({"zones": []}))
    assert ZoneStore(path).mode == MODE_FULL_FRAME


def test_invalid_mode(tmp_path):
    with pytest.raises(ValueError):
        ZoneStore(tmp_path / "z.json").replace([], "abc")
