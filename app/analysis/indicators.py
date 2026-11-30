"""Indicators. Pure math on candle tables, no trading functions."""
import pandas as pd


def ema(series, length):
    return series.ewm(span=length, adjust=False).mean()


def rsi(close, length=14):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / length, adjust=False, min_periods=length).mean()
    avg_loss = loss.ewm(alpha=1 / length, adjust=False, min_periods=length).mean()
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def atr(df, length=14):
    prev_close = df["close"].shift()
    true_range = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_close).abs(),
        (df["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / length, adjust=False, min_periods=length).mean()


def vwap_session(df):
    """VWAP that restarts every UTC day. Uses tick volume (forex has no real volume)."""
    typical = (df["high"] + df["low"] + df["close"]) / 3
    vol = df["tick_volume"].astype(float)
    day = df["time"].dt.date
    return (typical * vol).groupby(day).cumsum() / vol.groupby(day).cumsum()
