import pytest

from security_camera.zones import Zone, ZoneStore, parse_zones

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


def test_store_roundtrip(tmp_path):
    path = tmp_path / "zones.json"
    store = ZoneStore(path)
    assert store.zones == [] and not store.contains((1, 1))  # chưa có vùng thì không ai xâm nhập
    store.replace(parse_zones({"zones": [{"name": "A", "points": SQUARE}]}))
    assert store.contains((10, 10))
    assert ZoneStore(path).contains((10, 10))  # đọc lại từ file
