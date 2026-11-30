import sys

import numpy as np
import pandas as pd

d = pd.read_csv(r".\data\trend_trades.csv", parse_dates=["entry_time", "exit_time"])
start = pd.Timestamp(sys.argv[1] if len(sys.argv) > 1 else "2000-01-01")
d = d[d["entry_time"] >= start].sort_values("exit_time").reset_index(drop=True)
print(f"EXPLORATORY view: trades entered on or after {start:%Y-%m-%d}: {len(d)} trades, {d['symbol'].nunique()} markets")
print("The start date was chosen AFTER seeing the full results, so this is NOT a pass/fail test.\n")


def stat(x):
    a = np.asarray(x, float)
    n = len(a)
    if n == 0:
        return None
    w, l = a[a > 0].sum(), -a[a < 0].sum()
    se = a.std(ddof=1) / np.sqrt(n) if n > 1 else 0.0
    return {"n": n, "win": 100 * (a > 0).mean(), "avg": a.mean(), "c95": 1.96 * se, "c99": 2.576 * se,
            "pf": w / l if l > 0 else float("inf"), "tot": a.sum()}


def line(label, x):
    s = stat(x)
    if s is None:
        return f"  {label:<26} no trades"
    pf = "inf" if s["pf"] == float("inf") else f"{s['pf']:.2f}"
    return (f"  {label:<26} trades {s['n']:>4} | win {s['win']:>5.1f}% | avg {s['avg']:+.3f}R "
            f"(95% +/-{s['c95']:.3f}, 99% +/-{s['c99']:.3f}) | PF {pf} | total {s['tot']:+.1f}R")


print("ALL MARKETS")
print(line("net of normal costs", d["R"]))
print(line("net of double costs", d["R2"]))
s = stat(d["R"])
print(f"  Low end of the 99% margin: {s['avg'] - s['c99']:+.3f}R (above zero would be needed to pass)\n")

print("BY MARKET")
for sym, g in d.groupby("symbol"):
    print(line(sym, g["R"]))
mk = d.groupby("symbol")["R"].mean()
print(f"  Equal weight per market: average of the market averages = {mk.mean():+.3f}R\n")

print("BY 5-YEAR BLOCK (entry year)")
d["block"] = (d["entry_time"].dt.year // 5) * 5
for b, g in d.groupby("block"):
    print(line(f"{b} to {b + 4}", g["R"]))

print("\nCONCENTRATION")
srt = d["R"].sort_values(ascending=False)
for k in (5, 10):
    rest = srt.iloc[k:]
    print(f"  Average without the {k} best trades: {rest.mean():+.3f}R over {len(rest)} trades")
print("  The 10 biggest winners:")
big = d.sort_values("R", ascending=False).head(10)
for _, r in big.iterrows():
    print(f"    {r['entry_time']:%Y-%m-%d} {r['symbol']:<7} {r['side']:<4} {r['R']:+.1f}R  held {int(r['days'])} days")

print("\nSWAP SENSITIVITY (an ILLUSTRATION, not a measured cost): subtract k R per 30 days held")
for k in (0.0, 0.02, 0.05, 0.10):
    adj = d["R"] - k * d["days"] / 30.0
    print(f"  k = {k:.2f}R per 30 days: average {adj.mean():+.3f}R")

print("\nACCOUNT VIEW: 0.5% of current equity risked per trade, trades applied in exit order")
print("(ignores overlapping trades in different markets, so real risk at any moment would be higher)")
eq, peak, ddm, pt, longest = 1.0, 1.0, 0.0, d["exit_time"].iloc[0], pd.Timedelta(0)
worst_run = run = 0
for t, r in zip(d["exit_time"], d["R"]):
    eq *= max(0.0, 1 + 0.005 * r)
    if eq >= peak:
        peak, pt = eq, t
    else:
        ddm = max(ddm, 1 - eq / peak)
        longest = max(longest, t - pt)
    run = run + 1 if r < 0 else 0
    worst_run = max(worst_run, run)
yrs = (d["exit_time"].iloc[-1] - d["exit_time"].iloc[0]).days / 365.25
print(f"  1.00 -> {eq:.2f} over {yrs:.1f} years | max drawdown {100 * ddm:.1f}% | "
      f"longest time below a previous peak {longest.days / 365.25:.1f} years | longest losing streak {worst_run} trades")
