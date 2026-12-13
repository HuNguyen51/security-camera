from datetime import time

from security_camera.schedule import is_within_window, parse_hhmm


def test_daytime_window():
    s, e = parse_hhmm("08:00"), parse_hhmm("18:00")
    assert is_within_window(time(9, 0), s, e)
    assert is_within_window(time(8, 0), s, e)
    assert not is_within_window(time(18, 0), s, e)
    assert not is_within_window(time(23, 0), s, e)


def test_overnight_window():
    s, e = parse_hhmm("22:00"), parse_hhmm("06:00")
    assert is_within_window(time(23, 30), s, e)
    assert is_within_window(time(2, 0), s, e)
    assert not is_within_window(time(12, 0), s, e)


def test_equal_start_end_means_all_day():
    t = parse_hhmm("00:00")
    assert is_within_window(time(13, 0), t, t)
