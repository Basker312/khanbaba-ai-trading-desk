"""Swing strategy lab: frozen rules D and E. Analysis only. No trading functions."""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import MetaTrader5 as mt5

from app.core.mt5_data import connect, load_watchlist
from app.analysis.indicators import ema, atr
from run_strategies import fetch_m15, htf, ns, simulate, stats, show, DAY_NS, H_NS


def signals_D(m15_ns, h4, d1):
    e20, e50 = ema(h4["close"], 20).to_numpy(), ema(h4["close"], 50).to_numpy()
    a4 = atr(h4).to_numpy()
    o, h, l, c = (h4[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    de50, de200 = ema(d1["close"], 50).to_numpy(), ema(d1["close"], 200).to_numpy()
    dc = d1["close"].to_numpy(float)
    h4_av, d1_av = ns(h4["avail"]), ns(d1["avail"])
    kd = np.searchsorted(d1_av, h4_av, side="right") - 1
    out = []
    for i in range(60, len(h4)):
        k = kd[i]
        if k < 200 or not np.isfinite(a4[i]):
            continue
        up = dc[k] > de50[k] and de50[k] > de200[k]
        dn = dc[k] < de50[k] and de50[k] < de200[k]
        side = stop = None
        if up and l[i] <= e20[i] and c[i] > e50[i] and c[i] > o[i]:
            side, stop = "BUY", l[i] - 0.5 * a4[i]
        elif dn and h[i] >= e20[i] and c[i] < e50[i] and c[i] < o[i]:
            side, stop = "SELL", h[i] + 0.5 * a4[i]
        if side is None:
            continue
        idx = int(np.searchsorted(m15_ns, h4_av[i]))
        if idx >= len(m15_ns) - 1 or m15_ns[idx] - h4_av[i] > 8 * H_NS:
            continue
        out.append({"idx": idx, "dir": side, "stop": float(stop), "ref": float(a4[i]), "rmin": 0.3, "rmax": 4.0})
    return out


def signals_E(m15_ns, d1):
    hi20 = d1["high"].shift(1).rolling(20).max().to_numpy()
    lo20 = d1["low"].shift(1).rolling(20).min().to_numpy()
    ad = atr(d1).to_numpy()
    de50, de200 = ema(d1["close"], 50).to_numpy(), ema(d1["close"], 200).to_numpy()
    c = d1["close"].to_numpy(float)
    d1_av = ns(d1["avail"])
    out = []
    for i in range(210, len(d1)):
        if not np.isfinite(ad[i]) or not np.isfinite(hi20[i]):
            continue
        side = stop = None
        if c[i] > de50[i] and de50[i] > de200[i] and c[i] > hi20[i]:
            side, stop = "BUY", c[i] - 1.5 * ad[i]
        elif c[i] < de50[i] and de50[i] < de200[i] and c[i] < lo20[i]:
            side, stop = "SELL", c[i] + 1.5 * ad[i]
        if side is None:
            continue
        idx = int(np.searchsorted(m15_ns, d1_av[i]))
        if idx >= len(m15_ns) - 1 or m15_ns[idx] - d1_av[i] > 3 * DAY_NS:
            continue
        out.append({"idx": idx, "dir": side, "stop": float(stop), "ref": float(ad[i]), "rmin": 1.0, "rmax": 2.5})
    return out


def run(sigs, m15, spread, slip, target_r, max_bars):
    o, hi, lo, cl = (m15[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    busy, out = -1, []
    for s in sorted(sigs, key=lambda x: x["idx"]):
        i = s["idx"]
        if i <= busy or i >= len(o) - 1 or not np.isfinite(s["ref"]):
            continue
        entry, stop = o[i], s["stop"]
        if (s["dir"] == "BUY" and stop >= entry) or (s["dir"] == "SELL" and stop <= entry):
            continue
        risk = abs(entry - stop)
        if not (s["rmin"] * s["ref"] <= risk <= s["rmax"] * s["ref"]):
            continue
        target = entry + target_r * risk if s["dir"] == "BUY" else entry - target_r * risk
        res = simulate(s["dir"], i, stop, target, o, hi, lo, cl, spread, slip, max_bars)
        if not res:
            continue
        busy = res[2]
        out.append({"time": m15["time"].iloc[i], "direction": s["dir"], "R": round(res[0], 3), "exit": res[1]})
    return out


NAMES = {"D": "D. Swing pullback (D1 trend, H4 pullback, 2R, hold up to 15 days)",
         "E": "E. 20-day breakout (D1 trend, 3R, hold up to 30 days)"}


def main():
    args = sys.argv[1:]
    days, windows, cost, syms, k = 300, 3, 0.05, [], 0
    while k < len(args):
        if args[k] == "--days":
            days = int(args[k + 1]); k += 2
        elif args[k] == "--windows":
            windows = int(args[k + 1]); k += 2
        elif args[k] == "--cost":
            cost = float(args[k + 1]); k += 2
        else:
            syms.append(args[k].upper()); k += 1
    connect()
    items = load_watchlist()
    if syms:
        items = [i for i in items if i["name"] in syms]
    print(f"Swing lab: {windows} window(s) of {days} days, cost {cost} x M15 ATR (spread), half as slippage\n")
    rows, spans = [], []
    t_all = time.time()
    for item in items:
        sym = item["name"]
        print(f"[{sym}] loading history ...", flush=True)
        try:
            m15 = fetch_m15(sym, days * windows * 96 + 9000)
        except Exception as e:
            print(f"   skipped: {e}")
            continue
        info = mt5.symbol_info(sym)
        a15 = atr(m15).to_numpy()
        med = float(np.nanmedian(a15))
        spread = max(info.spread * info.point, cost * med)
        slip = 0.5 * cost * med
        m15_ns = ns(m15["time"])
        h4 = htf(m15, "4h", pd.Timedelta(hours=4))
        d1 = htf(m15, "1D", pd.Timedelta(days=1))
        end_ns = m15_ns[-1]
        spans.append((sym, m15["time"].iloc[0], m15["time"].iloc[-1]))
        plan = {"D": (signals_D(m15_ns, h4, d1), 2.0, 1440), "E": (signals_E(m15_ns, d1), 3.0, 2880)}
        counts = []
        for key, (sg, tr, mb) in plan.items():
            for t in run(sg, m15, spread, slip, tr, mb):
                w = int((end_ns - pd.Timestamp(t["time"]).value) // (days * DAY_NS))
                if w < windows:
                    rows.append({"strategy": key, "symbol": sym, "window": w, **t})
            counts.append(f"{key}:{len(sg)}")
        print(f"   candidate signals {' '.join(counts)}", flush=True)
    mt5.shutdown()
    if not rows:
        print("\nNo trades found.")
        return
    df = pd.DataFrame(rows)
    Path(r".\data").mkdir(exist_ok=True)
    df.to_csv(r".\data\swing_trades.csv", index=False)
    n_sym = df["symbol"].nunique()
    print("\n" + "=" * 86)
    print("RESULTS. R = multiples of the risk. Costs included. (+/-) is a rough 95% margin of error.")
    print("=" * 86)
    for key in "DE":
        d = df[df["strategy"] == key]
        print(f"\n{NAMES[key]}")
        for w in range(windows):
            show(f"window {w} ({'latest' if w == 0 else str(w * days) + 'd earlier'})", d[d["window"] == w]["R"])
        show("ALL WINDOWS", d["R"])
        print("  by symbol:")
        for sym, g in d.groupby("symbol"):
            show("   " + sym, g["R"])
        s = stats(d["R"])
        per = [len(d[d["window"] == w]) >= 10 and d[d["window"] == w]["R"].mean() > 0.10 for w in range(windows)]
        pos = sum(1 for _, g in d.groupby("symbol") if g["R"].mean() > 0)
        checks = [("at least 100 trades", s is not None and s["n"] >= 100),
                  (f"avg > +0.10R with 10+ trades in every window ({sum(per)}/{windows})", all(per)),
                  ("profit factor >= 1.2 overall", s is not None and s["pf"] >= 1.2),
                  (f"positive on more than half of the symbols ({pos}/{n_sym})", pos > n_sym / 2)]
        print("  PASS CRITERIA:")
        for text, ok in checks:
            print(f"    [{'PASS' if ok else 'FAIL'}] {text}")
        print("  VERDICT:", "promising, needs forward testing" if all(ok for _, ok in checks) else "does NOT pass")
    print(f"\nTrades saved to .\\data\\swing_trades.csv  (total time {time.time() - t_all:.0f}s)")
    print("\nHONEST WARNINGS")
    print("  - Five strategies have now been tried in total, so a pass could still be luck.")
    print("  - Swing trades are slow: expect few trades per window, so the margins of error are wide.")
    print("  - News is ignored. Server time is treated as UTC. Costs are an assumption.")
    for sym, a, b in spans:
        print(f"  - {sym}: history used {a:%Y-%m-%d} to {b:%Y-%m-%d}")


if __name__ == "__main__":
    main()
