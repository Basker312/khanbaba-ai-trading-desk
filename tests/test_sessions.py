from datetime import datetime, timedelta, timezone
from app.analysis.sessions import get_report, forex_status, fmt_delta

UTC = timezone.utc


def active(now):
    r = get_report(now)
    return {n: s["active"] for n, s in r["sessions"].items()}, r["overlap"]["active"]


def test_london_open_shifts_with_daylight_saving():
    # Winter (GMT): London opens 08:00 UTC, so 07:30 UTC is still closed.
    winter, _ = active(datetime(2026, 1, 15, 7, 30, tzinfo=UTC))
    assert winter["London"] is False
    # Summer (BST): London opens 07:00 UTC, so 07:30 UTC is already open.
    summer, _ = active(datetime(2026, 7, 15, 7, 30, tzinfo=UTC))
    assert summer["London"] is True


def test_overlap_in_winter_and_summer():
    _, o1 = active(datetime(2026, 1, 15, 14, 0, tzinfo=UTC))
    _, o2 = active(datetime(2026, 7, 15, 14, 0, tzinfo=UTC))
    assert o1 is True and o2 is True


def test_no_overlap_before_new_york_opens():
    _, o = active(datetime(2026, 1, 15, 9, 0, tzinfo=UTC))
    assert o is False


def test_asian_session_active_early_utc():
    s, _ = active(datetime(2026, 1, 15, 2, 0, tzinfo=UTC))
    assert s["Asian"] is True


def test_forex_closed_on_saturday():
    assert forex_status(datetime(2026, 11, 28, 12, 0, tzinfo=UTC))["open"] is False


def test_forex_sunday_reopen_is_17_00_new_york():
    # Nov 29 2026 is a Sunday. New York is on EST, so 17:00 NY = 22:00 UTC.
    assert forex_status(datetime(2026, 11, 29, 21, 0, tzinfo=UTC))["open"] is False
    assert forex_status(datetime(2026, 11, 29, 22, 30, tzinfo=UTC))["open"] is True


def test_forex_friday_close_is_17_00_new_york():
    assert forex_status(datetime(2026, 11, 27, 21, 30, tzinfo=UTC))["open"] is True
    assert forex_status(datetime(2026, 11, 27, 22, 30, tzinfo=UTC))["open"] is False


def test_forex_open_midweek():
    assert forex_status(datetime(2026, 11, 25, 12, 0, tzinfo=UTC))["open"] is True


def test_fmt_delta():
    assert fmt_delta(timedelta(hours=26, minutes=5)) == "1d 2h 5m"
    assert fmt_delta(timedelta(minutes=-5)) == "0m"
