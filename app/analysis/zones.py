"""Chart zones: unfilled fair value gaps, order-block CANDIDATES and equal highs/lows. Deterministic, no MT5.
An order-block candidate is NOT a confirmed institutional order block: it is the last opposite candle before a
displacement that broke the recent range, and price has not traded back into it since."""
import numpy as np
import pandas as pd

from app.analysis.indicators import atr
from app.analysis.levels import equal_levels, find_fvgs


def _ts(t):
    return int(pd.Timestamp(t).value // 10**9)


def order_block_candidates(df, atr_value, lookback=150, disp_mult=1.5, brk=10, max_out=4):
    n = len(df)
    if n < brk + 5 or not atr_value or atr_value <= 0:
        return []
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    out = []
    for i in range(max(brk, n - lookback), n - 3):
        if c[i] < o[i]:  # a bearish candle: possible bullish order block
            hi_prev = h[i - brk:i].max()
            k = next((k for k in range(i + 1, i + 4) if c[k] > hi_prev and c[k] - l[i] >= disp_mult * atr_value), None)
            if k is not None and not (l[k + 1:] <= h[i]).any():
                out.append({"type": "Bullish", "bottom": float(l[i]), "top": float(h[i]), "time": _ts(df["time"].iloc[i])})
        elif c[i] > o[i]:  # a bullish candle: possible bearish order block
            lo_prev = l[i - brk:i].min()
            k = next((k for k in range(i + 1, i + 4) if c[k] < lo_prev and h[i] - c[k] >= disp_mult * atr_value), None)
            if k is not None and not (h[k + 1:] >= l[i]).any():
                out.append({"type": "Bearish", "bottom": float(l[i]), "top": float(h[i]), "time": _ts(df["time"].iloc[i])})
    out.sort(key=lambda z: z["time"], reverse=True)
    return out[:max_out]


def compute_zones(df, max_fvg=6):
    empty = {"atr": None, "fvg": [], "ob": [], "liquidity": {"high": [], "low": []}}
    if len(df) <= 20:
        return empty
    a = float(atr(df).iloc[-1])
    if not np.isfinite(a) or a <= 0:
        return empty
    fvg = [{"type": g["type"], "bottom": g["bottom"], "top": g["top"], "time": _ts(g["time"])} for g in find_fvgs(df, a)]
    fvg.sort(key=lambda z: z["time"], reverse=True)
    return {"atr": a, "fvg": fvg[:max_fvg], "ob": order_block_candidates(df, a), "liquidity": equal_levels(df, a)}


# END OF FILE
