"""Trend-following test. Rules fixed in advance. Analysis only. No trading functions."""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import MetaTrader5 as mt5

from app.core.mt5_data import connect, TIMEFRAMES
from app.analysis.indicators import atr

DEFAULT = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD", "XAGUSD", "XCUUSD", "BTCUSD"]
ENTRY_N, EXIT_N, ATR_N, STOP_ATR, COST_K = 55, 20, 20, 2.0, 0.03


def fetch_d1(sym):
    mt5.symbol_select(sym, True)
    rates = None
    for _ in range(20):
        rates = mt5.copy_rates_from_pos(sym, TIMEFRAMES["D1"], 0, 100000)
        if rates is not None and len(rates) > 0:
            break
        time.sleep(0.5)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"no daily data: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df = df.iloc[:-1].reset_index(drop=True)  # drop the candle still forming
    from app.core.dailyfix import merge_sundays
    return merge_sundays(df)


def run_symbol(df, spread_px):
    n = len(df)
    o, h, l, c = (df[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    a = atr(df, ATR_N).to_numpy(float)
    hh = df["high"].shift(1).rolling(ENTRY_N).max().to_numpy(float)
    ll = df["low"].shift(1).rolling(ENTRY_N).min().to_numpy(float)
    xh = df["high"].shift(1).rolling(EXIT_N).max().to_numpy(float)
    xl = df["low"].shift(1).rolling(EXIT_N).min().to_numpy(float)
    out = []
    i = ENTRY_N + ATR_N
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
        out.append({"entry_time": df["time"].iloc[i + 1], "exit_time": df["time"].iloc[exit_day],
                    "side": "BUY" if side == 1 else "SELL", "entry": entry, "stop": stop, "exit": exit_px,
                    "reason": reason, "days": int(exit_day - (i + 1)), "gross_R": gross, "cost_R": cost_px / risk})
        i = exit_day
    return out


def stat(x):
    a = np.asarray(x, dtype=float)
    n = len(a)
    if n == 0:
        return None
    wins, losses = a[a > 0].sum(), -a[a < 0].sum()
    se = a.std(ddof=1) / np.sqrt(n) if n > 1 else 0.0
    return {"n": n, "win": 100 * (a > 0).mean(), "avg": a.mean(), "ci95": 1.96 * se, "ci99": 2.576 * se,
            "pf": wins / losses if losses > 0 else float("inf"), "total": a.sum()}


def line(label, a):
    s = stat(a)
    if s is None:
        return f"  {label:<26} no trades"
    pf = "inf" if s["pf"] == float("inf") else f"{s['pf']:.2f}"
    return (f"  {label:<26} trades {s['n']:>4} | win {s['win']:>5.1f}% | avg {s['avg']:+.3f}R (+/-{s['ci95']:.3f}) "
            f"| PF {pf:>5} | total {s['total']:+.1f}R")


def drawdown(a):
    eq = np.cumsum(np.asarray(a, dtype=float))
    return float((np.maximum.accumulate(np.concatenate(([0.0], eq)))[1:] - eq).max()) if len(eq) else 0.0


def main():
    syms = [x.upper() for x in sys.argv[1:]] or DEFAULT
    print("RULES (fixed before the test, not tuned afterwards)")
    print(f"  Entry: daily close above the highest high of the previous {ENTRY_N} days (buy) or below the lowest low (sell); fill at the next open")
    print(f"  Stop : {STOP_ATR} x ATR({ATR_N}) from the entry, fixed")
    print(f"  Exit : daily close beyond the previous {EXIT_N}-day opposite extreme; fill at the next open; no profit target")
    print(f"  Cost : round trip = larger of {COST_K} x ATR and 2 x the broker's current spread; double cost = twice that\n")
    connect()
    rows, tested = [], []
    for sym in syms:
        info = mt5.symbol_info(sym)
        if info is None:
            print(f"[{sym}] not found at this broker: skipped")
            continue
        print(f"[{sym}] loading daily history ...", flush=True)
        try:
            df = fetch_d1(sym)
        except Exception as e:
            print(f"[{sym}] skipped: {e}")
            continue
        if len(df) < 1000:
            print(f"[{sym}] skipped: only {len(df)} daily candles (less than about 4 years)")
            continue
        tr = run_symbol(df, info.spread * info.point)
        for t in tr:
            t["symbol"] = sym
        rows += tr
        tested.append(sym)
        yrs = (df["time"].iloc[-1] - df["time"].iloc[0]).days / 365.25
        print(f"[{sym}] daily data {df['time'].iloc[0]:%Y-%m-%d} to {df['time'].iloc[-1]:%Y-%m-%d} ({yrs:.1f} years): {len(tr)} trades")
    mt5.shutdown()
    if not rows:
        print("\nNo trades found.")
        return

    d = pd.DataFrame(rows)
    d["R"] = d["gross_R"] - d["cost_R"]
    d["R2"] = d["gross_R"] - 2 * d["cost_R"]
    d["year"] = d["entry_time"].dt.year
    Path(r".\data").mkdir(exist_ok=True)
    d.to_csv(r".\data\trend_trades.csv", index=False)

    print("\n" + "=" * 100)
    print("RESULTS (R = multiples of the initial risk; (+/-) is a 95% margin of error)")
    print("=" * 100)
    print(line("ALL, normal cost", d["R"]))
    print(line("ALL, double cost", d["R2"]))
    print(line("ALL, before costs", d["gross_R"]))
    print(f"  Max drawdown (pooled, in exit order): {drawdown(d.sort_values('exit_time')['R']):.1f}R")
    print(f"  Average holding time: {d['days'].mean():.0f} days | exits: " +
          ", ".join(f"{k} {v}" for k, v in d["reason"].value_counts().items()))

    print("\nBY MARKET (normal cost)")
    sym_avg = {}
    for sym, g in d.groupby("symbol"):
        sym_avg[sym] = g["R"].mean()
        print(line(sym, g["R"]) + f" | double cost avg {g['R2'].mean():+.3f}R")

    print("\nBY YEAR OF ENTRY (all markets pooled, normal cost)")
    yr_ok = []
    for y, g in d.groupby("year"):
        print(line(str(y), g["R"]))
        if len(g) >= 5:
            yr_ok.append(g["R"].mean() > 0)

    mid = d["entry_time"].min() + (d["entry_time"].max() - d["entry_time"].min()) / 2
    first, second = d[d["entry_time"] < mid]["R"], d[d["entry_time"] >= mid]["R"]
    print(f"\nHALVES (split at {mid:%Y-%m-%d})")
    print(line("first half", first))
    print(line("second half", second))

    srt = d["R"].sort_values(ascending=False)
    top5, rest = srt.head(5), srt.iloc[5:]
    print("\nCONCENTRATION")
    print(f"  Average without the 5 best trades: {rest.mean():+.3f}R over {len(rest)} trades")
    if d["R"].sum() > 0:
        print(f"  The 5 best trades make {100 * top5.sum() / d['R'].sum():.0f}% of the total profit")

    s, s2 = stat(d["R"]), stat(d["R2"])
    checks = [
        ("at least 150 trades", s["n"] >= 150),
        (f"low end of the 99% margin is above zero ({s['avg'] - s['ci99']:+.3f}R)", s["avg"] - s["ci99"] > 0),
        (f"still positive at double cost ({s2['avg']:+.3f}R)", s2["avg"] > 0),
        (f"positive in at least 60% of years ({sum(yr_ok)}/{len(yr_ok)})", len(yr_ok) > 0 and sum(yr_ok) / len(yr_ok) >= 0.6),
        (f"positive on more than half of the markets ({sum(v > 0 for v in sym_avg.values())}/{len(sym_avg)})",
         sum(v > 0 for v in sym_avg.values()) > len(sym_avg) / 2),
        ("positive in both halves of the period", len(first) > 0 and len(second) > 0 and first.mean() > 0 and second.mean() > 0),
    ]
    print("\nPASS CRITERIA")
    for text, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {text}")
    print("VERDICT:", "promising: needs a forward test before it means anything" if all(ok for _, ok in checks) else "does NOT pass")

    print("\nHONEST WARNINGS")
    print("  - Overnight swap/financing is NOT included. Trades are held for weeks, so swaps can reduce (or add to) the result.")
    print("  - Forex majors move together, so these markets are fewer independent bets than they look. Real margins are wider.")
    print("  - This is the sixth strategy family tested. A pass could still be luck, so it would need a forward test.")
    print("  - Costs use today's spread for all years. News, rollover gaps and weekend gaps are as the broker's data shows them.")
    print(f"  - Trades saved to .\\data\\trend_trades.csv. Markets tested: {', '.join(tested)}")


main()
