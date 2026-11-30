import pandas as pd

from app.core.dailyfix import merge_sundays


def make(rows):
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "tick_volume"])
    df["time"] = pd.to_datetime(df["time"])
    return df


WEEK = [("2026-11-0%d" % k, 1, 2, 0.5, 1.5, 1000) for k in range(2, 7)]


def test_sunday_stub_is_merged_into_monday():
    out = merge_sundays(make(WEEK + [("2026-11-08", 10, 12, 9, 11, 50), ("2026-11-09", 11, 11.5, 10.5, 11.2, 1000)]))
    assert len(out) == 6
    mon = out.iloc[-1]
    assert mon["open"] == 10 and mon["high"] == 12 and mon["low"] == 9 and mon["tick_volume"] == 1050


def test_full_size_sunday_is_kept_for_crypto():
    out = merge_sundays(make(WEEK + [("2026-11-08", 10, 12, 9, 11, 800), ("2026-11-09", 11, 11.5, 10.5, 11.2, 1000)]))
    assert len(out) == 7


def test_trailing_sunday_without_monday_is_kept():
    out = merge_sundays(make(WEEK + [("2026-11-08", 10, 12, 9, 11, 50)]))
    assert len(out) == 6
