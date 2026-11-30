"""Liquidity levels and fair value gaps. Pure analysis, no trading functions."""
import pandas as pd

from app.analysis.structure import find_swings


def _prior_levels_old(df):
    """df includes the still-forming last candle, so the previous period is the second last."""
    if len(df) < 2:
        return None
    p = df.iloc[-2]
    return {"high": float(p["high"]), "low": float(p["low"]), "time": p["time"]}


def equal_levels(df, atr_value, k=3, tol_mult=0.15, lookback=12):
    """Swing highs (or lows) within 0.15 x ATR of each other = equal highs/lows.
    'swept' means price has since traded beyond the level."""
    swings = find_swings(df, k)
    tol = atr_value * tol_mult
    result = {"high": [], "low": []}
    for kind in ("high", "low"):
        pts = [s for s in swings if s[0] == kind][-lookback:]
        used = set()
        for i, a in enumerate(pts):
            if i in used:
                continue
            group = [a]
            for j in range(i + 1, len(pts)):
                if j not in used and abs(pts[j][2] - a[2]) <= tol:
                    group.append(pts[j])
                    used.add(j)
            if len(group) >= 2:
                level = sum(g[2] for g in group) / len(group)
                last_idx = max(g[1] for g in group)
                after = df.iloc[last_idx + 1:]
                if kind == "high":
                    swept = bool((after["high"] > level + tol).any())
                else:
                    swept = bool((after["low"] < level - tol).any())
                result[kind].append({"level": level, "touches": len(group), "swept": swept})
    return result


def find_fvgs(df, atr_value, min_size_mult=0.3, scan=150):
    """Three-candle fair value gaps that price has not fully filled yet."""
    out = []
    n = len(df)
    for i in range(max(2, n - scan), n):
        h0, l0 = df["high"].iloc[i - 2], df["low"].iloc[i - 2]
        h2, l2 = df["high"].iloc[i], df["low"].iloc[i]
        after = df.iloc[i + 1:]
        if l2 > h0 and (l2 - h0) >= min_size_mult * atr_value:
            filled = (not after.empty) and bool((after["low"] <= h0).any())
            if not filled:
                out.append({"type": "Bullish", "bottom": float(h0), "top": float(l2),
                            "time": df["time"].iloc[i - 1]})
        elif h2 < l0 and (l0 - h2) >= min_size_mult * atr_value:
            filled = (not after.empty) and bool((after["high"] >= l0).any())
            if not filled:
                out.append({"type": "Bearish", "bottom": float(h2), "top": float(l0),
                            "time": df["time"].iloc[i - 1]})
    return out


PERIOD = {"M1": pd.Timedelta(minutes=1), "M5": pd.Timedelta(minutes=5), "M15": pd.Timedelta(minutes=15), "M30": pd.Timedelta(minutes=30),
          "H1": pd.Timedelta(hours=1), "H4": pd.Timedelta(hours=4), "D1": pd.Timedelta(days=1),
          "W1": pd.Timedelta(days=7)}


def candle_complete(start, tf, last_tick, now, quiet_hours=3):
    """True when the candle starting at `start` can no longer change: its period is over,
    or the market has gone quiet (no new tick for several hours, e.g. over a weekend)."""
    start, now = pd.Timestamp(start), pd.Timestamp(now)
    end = start + pd.offsets.MonthBegin(1) if tf == "MN1" else start + PERIOD[tf]
    if end <= now:
        return True
    return last_tick is not None and (now - pd.Timestamp(last_tick)) > pd.Timedelta(hours=quiet_hours)


def closed_only(df, tf, last_tick, now):
    """Drop the last candle only when it is still forming."""
    d = df.reset_index(drop=True)
    if len(d) and candle_complete(d["time"].iloc[-1], tf, last_tick, now):
        return d
    return d.iloc[:-1].reset_index(drop=True)


def prior_levels(df, tf=None, last_tick=None, now=None):
    """High and low of the previous completed period. With tf/last_tick/now it also works on closed
    markets, where the last candle is already complete. Without them: the old rule (second-last candle)."""
    if len(df) < 1:
        return None
    if tf is not None and now is not None and candle_complete(df["time"].iloc[-1], tf, last_tick, now):
        p = df.iloc[-1]
    elif len(df) >= 2:
        p = df.iloc[-2]
    else:
        return None
    return {"high": float(p["high"]), "low": float(p["low"]), "time": p["time"]}
