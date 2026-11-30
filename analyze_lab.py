import sys

import numpy as np
import pandas as pd

NAMES = {"A": "A. Trend pullback (M15)", "B": "B. London opening range", "C": "C. Previous-day sweep",
         "D": "D. Swing pullback (H4)", "E": "E. 20-day breakout"}


def stats(a):
    a = np.asarray(a, dtype=float)
    n = len(a)
    if n == 0:
        return None
    wins, losses = a[a > 0].sum(), -a[a < 0].sum()
    return {"n": n, "avg": a.mean(), "ci": 1.96 * a.std(ddof=1) / np.sqrt(n) if n > 1 else 0.0,
            "pf": wins / losses if losses > 0 else float("inf"), "total": a.sum(), "win": 100 * (a > 0).mean()}


if len(sys.argv) < 3:
    print("Usage: python analyze_lab.py <normal-cost csv> <double-cost csv>")
    raise SystemExit(1)
lo, hi = pd.read_csv(sys.argv[1]), pd.read_csv(sys.argv[2])
verdicts = []
for key in sorted(lo["strategy"].unique()):
    d, h = lo[lo["strategy"] == key], hi[hi["strategy"] == key]
    s, s2 = stats(d["R"]), stats(h["R"])
    per = d.groupby("window")["R"].mean().sort_index()
    pos = int((per > 0).sum())
    print(f"\n{NAMES.get(key, key)}")
    print(f"  normal cost: trades {s['n']}, win {s['win']:.1f}%, avg {s['avg']:+.3f}R (+/-{s['ci']:.3f}), PF {s['pf']:.2f}, total {s['total']:+.1f}R")
    if s2:
        print(f"  double cost: trades {s2['n']}, avg {s2['avg']:+.3f}R (+/-{s2['ci']:.3f}), PF {s2['pf']:.2f}")
    print("  yearly avg R (latest year first): " + "  ".join(f"{v:+.2f}" for v in per.values))
    checks = [("at least 100 trades", s["n"] >= 100),
              ("low end of the margin of error is above zero (normal cost)", s["avg"] - s["ci"] > 0),
              ("still positive at double cost", bool(s2) and s2["avg"] > 0),
              (f"positive in at least 8 yearly windows ({pos}/{len(per)})", pos >= 8)]
    for text, ok in checks:
        print(f"    [{'PASS' if ok else 'FAIL'}] {text}")
    verdicts.append((key, all(ok for _, ok in checks)))
print("\nSUMMARY: " + ", ".join(f"{k}: {'PASS' if v else 'no'}" for k, v in verdicts))
print("Five strategies were tested, so one passing by luck is possible: a pass would still need a forward test.")
