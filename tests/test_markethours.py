from datetime import datetime, timezone

from app.analysis import markethours as mh


def U(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)


def st(cat, s):
    return mh.status(cat, U(s), mh.DEFAULT)


def test_forex_week_in_winter():
    assert st("forex", "2026-11-27 21:59")["open"] is True
    assert st("forex", "2026-11-27 22:00")["open"] is False
    assert st("forex", "2026-11-29 21:59")["open"] is False
    s = st("forex", "2026-11-29 17:37")
    assert s["open"] is False and s["reopen"] == U("2026-11-29 22:00")
    assert st("forex", "2026-11-29 22:00")["open"] is True


def test_metals_reopen_an_hour_after_forex():
    assert st("metal", "2026-11-27 21:59")["open"] is True
    assert st("metal", "2026-11-27 22:00")["open"] is False
    s = st("metal", "2026-11-29 22:30")
    assert s["open"] is False and s["reopen"] == U("2026-11-29 23:00")
    assert st("metal", "2026-11-29 23:00")["open"] is True


def test_metals_daily_break():
    assert st("metal", "2026-11-30 21:59")["open"] is True
    s = st("metal", "2026-11-30 22:30")
    assert s["open"] is False and "daily break" in s["text"] and s["reopen"] == U("2026-11-30 23:00")
    assert st("metal", "2026-11-30 23:00")["open"] is True


def test_copper_hours_match_the_broker_history():
    s = st("commodity", "2026-11-29 17:37")
    assert s["open"] is False and s["reopen"] == U("2026-11-30 01:00")
    assert st("commodity", "2026-11-30 00:59")["open"] is False
    assert st("commodity", "2026-11-30 01:00")["open"] is True
    assert st("commodity", "2026-11-30 18:59")["open"] is True
    s = st("commodity", "2026-11-30 19:00")
    assert s["open"] is False and s["reopen"] == U("2026-12-01 01:00")
    assert st("commodity", "2026-11-27 18:59")["open"] is True
    assert st("commodity", "2026-11-27 19:00")["open"] is False


def test_daylight_saving_shifts_the_close():
    assert st("metal", "2026-07-10 20:59")["open"] is True
    assert st("metal", "2026-07-10 21:00")["open"] is False


def test_crypto_always_open_and_unknown_categories_use_forex():
    assert st("crypto", "2026-11-29 17:37")["open"] is True
    s = st("something_new", "2026-11-29 17:37")
    assert s["open"] is False and "assumed" in s["text"]
