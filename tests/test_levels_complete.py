import pandas as pd

from app.analysis.levels import candle_complete, closed_only, prior_levels

T = pd.Timestamp


def daily(days):
    rows = [(T(d), 10 + i, 20 + i, 5 + i, 15 + i, 100) for i, d in enumerate(days)]
    return pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "tick_volume"])


DF = daily(["2026-11-25", "2026-11-26", "2026-11-27"])


def test_weekday_last_candle_is_still_forming():
    now, tick = T("2026-11-27 10:00"), T("2026-11-27 09:59")
    assert candle_complete(DF["time"].iloc[-1], "D1", tick, now) is False
    assert prior_levels(DF, "D1", tick, now)["time"] == T("2026-11-26")
    assert len(closed_only(DF, "D1", tick, now)) == 2


def test_weekend_last_candle_is_complete():
    now, tick = T("2026-11-29 17:22"), T("2026-11-27 19:44")
    assert candle_complete(DF["time"].iloc[-1], "D1", tick, now) is True
    assert prior_levels(DF, "D1", tick, now)["time"] == T("2026-11-27")
    assert len(closed_only(DF, "D1", tick, now)) == 3


def test_old_behaviour_without_arguments():
    assert prior_levels(DF)["time"] == T("2026-11-26")
    assert prior_levels(DF.iloc[:1]) is None


def test_quiet_market_counts_as_complete_even_on_the_same_day():
    now, tick = T("2026-11-27 23:30"), T("2026-11-27 19:44")
    assert candle_complete(T("2026-11-27"), "D1", tick, now) is True


def test_other_periods():
    assert candle_complete(T("2026-11-01"), "MN1", T("2026-11-30 10:00"), T("2026-11-30 10:05")) is False
    assert candle_complete(T("2026-11-01"), "MN1", T("2026-12-01 00:05"), T("2026-12-01 00:10")) is True
    assert candle_complete(T("2026-11-22"), "W1", T("2026-11-27 19:44"), T("2026-11-29 17:22")) is True
    assert candle_complete(T("2026-11-27 16:00"), "H4", T("2026-11-27 19:44"), T("2026-11-29 17:22")) is True
    assert candle_complete(T("2026-11-27 16:00"), "H4", T("2026-11-27 19:59"), T("2026-11-27 20:00")) is True
    assert candle_complete(T("2026-11-27 16:00"), "H4", T("2026-11-27 19:59"), T("2026-11-27 19:59")) is False
