import sys
from pathlib import Path

import numpy as np
import pandas as pd

p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r".\data\backtest_trades_skip0.csv")
df = pd.read_csv(p, parse_dates=["time"]).sort_values("time").reset_index(drop=True)
end = df["time"].max()
print(f"{len(df)} trades from {df['time'].min():%Y-%m-%d} to {end:%Y-%m-%d} "
      f"({(end - df['time'].min()).days / 365.25:.1f} years)\n")


def stat(x):
    a = np.asarray(x, dtype=float)
    n = len(a)
    if n == 0:
        return "no trades"
    wins, losses = a[a > 0].sum(), -a[a < 0].sum()
    pf = wins / losses if losses > 0 else float("inf")
    ci = 1.96 * a.std(ddof=1) / np.sqrt(n) if n > 1 else 0.0
    eq = np.cumsum(a)
    dd = (np.maximum.accumulate(np.concatenate(([0.0], eq)))[1:] - eq).max()
    return (f"trades {n:>4} | win {100 * (a > 0).mean():>5.1f}% | avg {a.mean():+.2f}R (+/-{ci:.2f}) | "
            f"PF {pf:.2f} | total {a.sum():+.1f}R | max drawdown {dd:.1f}R")


df["yr"] = ((end - df["time"]).dt.days // 365).astype(int)
for col, name in (("R_far", "FARTHEST real target"), ("R_near", "NEAREST real target")):
    print(name)
    for w in sorted(df["yr"].unique()):
        label = f"{w * 12} to {(w + 1) * 12} months ago"
        print(f"  {label:<22} {stat(df[df['yr'] == w][col])}")
    print(f"  {'ALL':<22} {stat(df[col])}")
    live = df[df["live_setup"]]
    print(f"  {'score 70+ & confirmed':<22} {stat(live[col])}\n")

print("BY DIRECTION (farthest target)")
for d, g in df.groupby("direction"):
    print(f"  {d:<22} {stat(g['R_far'])}")
print("\nBY SESSION (farthest target)")
for s, g in df.groupby("session"):
    print(f"  {s:<22} {stat(g['R_far'])}")
