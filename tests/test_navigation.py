from audiocsv.config import SonificationConfig
from audiocsv.navigation import Navigator, ScanState, speed_from_key


def test_navigator_stops_at_both_ends():
    nav = Navigator(3)
    assert not nav.backward()
    assert nav.forward() and nav.forward()
    assert not nav.forward() and nav.position == 2
    assert nav.backward() and nav.position == 1


def test_first_point_is_held_for_a_full_step():
    config = SonificationConfig()  # 1.2 s at speed 1
    scan = ScanState(3, 1, config, now=0.0)
    assert scan.tick(0.016) is None  # v0.1 skipped the first point here
    assert scan.tick(1.19) is None
    assert scan.tick(1.2) == 1
    assert scan.tick(2.4) == 2
    assert scan.tick(3.6) is None and scan.finished and scan.position == 2


def test_pause_and_resume_replay_current_point():
    scan = ScanState(5, 6, SonificationConfig(), now=0.0)
    assert scan.toggle_pause(0.1) is True
    assert scan.tick(10.0) is None
    assert scan.toggle_pause(10.0) is False
    assert scan.tick(10.1) is None
    assert scan.tick(10.2) == 1


def test_speed_change_reschedules():
    scan = ScanState(5, 1, SonificationConfig(), now=0.0)
    scan.set_speed(6, 0.5)
    assert scan.speed == 6 and scan.tick(0.69) is None and scan.tick(0.7) == 1
    scan.set_speed(42, 1.0)
    assert scan.speed == 6


def test_single_point_scan_finishes():
    scan = ScanState(1, 6, SonificationConfig(), now=0.0)
    assert scan.tick(1.0) is None and scan.finished


def test_speed_from_key():
    digit_zero = 48
    keypad_zero = 1073741922
    assert speed_from_key(51, digit_zero, keypad_zero) == 3
    for speed, key in enumerate(range(1073741913, 1073741919), start=1):
        assert speed_from_key(key, digit_zero, keypad_zero) == speed
    for key in (digit_zero, digit_zero + 7, keypad_zero, keypad_zero - 1, keypad_zero + 6):
        assert speed_from_key(key, digit_zero, keypad_zero) is None
