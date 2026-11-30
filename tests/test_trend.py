import numpy as np
import pandas as pd
import pytest

from app.analysis import trend
from app.analysis.indicators import atr

BREAK = (100.0, 111.0, 100.0, 110.0)
DAY2 = (110.0, 112.0, 109.0, 111.0)


def make(tail):
    t = np.arange(200)
    c = 100 + np.sin(t / 5.0)
    rows = [(x, x + 0.5, x - 0.5, x) for x in c] + list(tail)
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df["time"] = pd.date_range("2024-01-01", periods=len(df), freq="D")
    df["tick_volume"] = 1000
    return df


def test_breakout_opens_a_buy_at_the_next_open():
    df = make([BREAK, DAY2, (111.0, 116.0, 110.0, 115.0)])
    trades = trend.replay(df, 0.0)
    assert len(trades) == 1
    t = trades[0]
    a = float(atr(df, 20).iloc[200])
    assert t["side"] == "BUY" and t["status"] == "open" and t["reason"] == "open at end"
    assert t["signal_time"] == df["time"].iloc[200]
    assert t["entry"] == 110.0
    assert t["stop"] == pytest.approx(110.0 - 2 * a)
    assert t["cost_R"] > 0 and t["mark"] == 115.0


def test_gap_through_the_stop_fills_at_the_worse_price():
    df = make([BREAK, DAY2, (95.0, 96.0, 90.0, 92.0)])
    t = trend.replay(df, 0.0)[0]
    assert t["reason"] == "stop" and t["status"] == "closed"
    assert t["exit"] == 95.0
    assert t["gross_R"] < -1


def test_start_index_blocks_earlier_signals():
    df = make([BREAK, DAY2, (111.0, 116.0, 110.0, 115.0)])
    assert trend.replay(df, 0.0, start_i=len(df)) == []


def test_sell_side():
    df = make([(100.0, 100.0, 89.0, 90.0), (90.0, 91.0, 89.0, 90.0), (90.0, 90.5, 85.0, 86.0)])
    t = trend.replay(df, 0.0)[0]
    assert t["side"] == "SELL" and t["entry"] == 90.0 and t["stop"] > 90.0


def test_watch_levels_use_completed_days_only():
    df = make([BREAK, DAY2, (111.0, 116.0, 110.0, 115.0)])
    w = trend.watch_levels(df)
    done = df.iloc[:-1]
    assert w["buy_trigger"] == pytest.approx(done["high"].iloc[-55:].max())
    assert w["sell_trigger"] == pytest.approx(done["low"].iloc[-55:].min())
    assert w["exit_long"] == pytest.approx(done["low"].iloc[-20:].min())
    assert w["price"] == 115.0 and w["dist_buy"] < 0
