import numpy as np
import pandas as pd

from app.analysis.indicators import ema, rsi, atr
from app.analysis.structure import analyze_structure
from app.analysis.levels import find_fvgs
from app.analysis.analyze import dir_of


def frame(close, spread=0.1):
    close = np.asarray(close, dtype=float)
    return pd.DataFrame({
        "time": pd.date_range("2026-01-01", periods=len(close), freq="h"),
        "open": close, "high": close + spread, "low": close - spread, "close": close,
        "tick_volume": 100,
    })


def test_ema_of_constant_is_constant():
    s = pd.Series([5.0] * 100)
    assert abs(ema(s, 20).iloc[-1] - 5.0) < 1e-9


def test_rsi_of_rising_series_is_high():
    assert rsi(pd.Series(np.arange(1, 80, dtype=float))).iloc[-1] > 99


def test_rsi_of_falling_series_is_low():
    assert rsi(pd.Series(np.arange(80, 1, -1, dtype=float))).iloc[-1] < 1


def test_atr_of_constant_range():
    df = pd.DataFrame({"high": [101.0] * 60, "low": [99.0] * 60, "close": [100.0] * 60})
    assert abs(atr(df).iloc[-1] - 2.0) < 1e-9


def test_uptrend_is_bullish_and_downtrend_is_bearish():
    t = np.arange(200)
    wave = 5 * np.sin(2 * np.pi * t / 20)
    up = analyze_structure(frame(100 + 0.1 * t + wave))
    down = analyze_structure(frame(100 - 0.1 * t + wave))
    assert up["bias"].startswith("Bullish")
    assert down["bias"].startswith("Bearish")


def test_structure_needs_enough_swings():
    assert analyze_structure(frame([100.0] * 5))["bias"] == "Unclear"


def test_dir_of():
    assert dir_of("Bullish (breakout)") == "BUY"
    assert dir_of("Bearish") == "SELL"
    assert dir_of("Sideways/Transitioning") == "NEUTRAL"


def candles(rows):
    df = pd.DataFrame(rows, columns=["high", "low"])
    df["time"] = pd.date_range("2026-01-01", periods=len(df), freq="h")
    return df


def test_bullish_fvg_found_when_unfilled():
    df = candles([(100, 99), (104, 100), (105, 102), (106, 103), (107, 104)])
    gaps = find_fvgs(df, atr_value=1.0)
    assert len(gaps) == 1
    assert gaps[0]["type"] == "Bullish"
    assert gaps[0]["bottom"] == 100 and gaps[0]["top"] == 102


def test_fvg_dropped_once_filled():
    df = candles([(100, 99), (104, 100), (105, 102), (106, 103), (107, 104), (104, 99)])
    assert find_fvgs(df, atr_value=1.0) == []


def test_tiny_gap_ignored():
    df = candles([(100, 99), (101, 99.5), (101.2, 100.1), (102, 101), (103, 102)])
    assert find_fvgs(df, atr_value=5.0) == []
