"""Trend-following rules (frozen). Same logic as run_trend.py, plus signal_time and a start index
so it can run as a forward test. Analysis only: no trading functions."""
import numpy as np

from app.analysis.indicators import atr

ENTRY_N, EXIT_N, ATR_N, STOP_ATR, COST_K = 55, 20, 20, 2.0, 0.03


def replay(df, spread_px, start_i=0):
    n = len(df)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df, ATR_N).to_numpy(float)
    hh = df["high"].shift(1).rolling(ENTRY_N).max().to_numpy(float)
    ll = df["low"].shift(1).rolling(ENTRY_N).min().to_numpy(float)
    xh = df["high"].shift(1).rolling(EXIT_N).max().to_numpy(float)
    xl = df["low"].shift(1).rolling(EXIT_N).min().to_numpy(float)
    out = []
    i = max(ENTRY_N + ATR_N, int(start_i))
    while i < n - 1:
        side = 0
        if np.isfinite(hh[i]) and np.isfinite(ll[i]) and np.isfinite(a[i]) and a[i] > 0:
            if c[i] > hh[i]:
                side = 1
            elif c[i] < ll[i]:
                side = -1
        if side == 0:
            i += 1
            continue
        entry = o[i + 1]
        risk = STOP_ATR * a[i]
        stop = entry - side * risk
        exit_px = exit_day = reason = None
        j = i + 1
        while j < n:
            if side == 1 and l[j] <= stop:
                exit_px, exit_day, reason = min(stop, o[j]), j, "stop"
                break
            if side == -1 and h[j] >= stop:
                exit_px, exit_day, reason = max(stop, o[j]), j, "stop"
                break
            if j + 1 < n and np.isfinite(xl[j]) and np.isfinite(xh[j]):
                if (side == 1 and c[j] < xl[j]) or (side == -1 and c[j] > xh[j]):
                    exit_px, exit_day, reason = o[j + 1], j + 1, "channel"
                    break
            j += 1
        if exit_px is None:
            exit_px, exit_day, reason = c[n - 1], n - 1, "open at end"
        gross = side * (exit_px - entry) / risk
        cost_px = max(COST_K * a[i], 2 * spread_px)
        is_open = reason == "open at end"
        out.append({"side": "BUY" if side == 1 else "SELL",
                    "signal_time": df["time"].iloc[i], "entry_time": df["time"].iloc[i + 1],
                    "entry": float(entry), "stop": float(stop), "atr": float(a[i]), "risk": float(risk),
                    "status": "open" if is_open else "closed",
                    "exit_time": None if is_open else df["time"].iloc[exit_day],
                    "exit": None if is_open else float(exit_px),
                    "mark": float(exit_px) if is_open else None,
                    "reason": reason, "gross_R": float(gross), "cost_R": float(cost_px / risk)})
        i = exit_day
    return out


def watch_levels(df):
    """Levels for the NEXT daily close, from completed candles only (the last row is the forming day)."""
    d = df.iloc[:-1].reset_index(drop=True)
    if len(d) < ENTRY_N + ATR_N + 2:
        return None
    a = float(atr(d, ATR_N).iloc[-1])
    if not np.isfinite(a) or a <= 0:
        return None
    price = float(df["close"].iloc[-1])
    buy = float(d["high"].iloc[-ENTRY_N:].max())
    sell = float(d["low"].iloc[-ENTRY_N:].min())
    return {"price": price, "last_close": float(d["close"].iloc[-1]), "atr": a,
            "buy_trigger": buy, "sell_trigger": sell,
            "exit_long": float(d["low"].iloc[-EXIT_N:].min()), "exit_short": float(d["high"].iloc[-EXIT_N:].max()),
            "dist_buy": (buy - price) / a, "dist_sell": (price - sell) / a}
