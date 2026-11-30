"""Strategy lab: tests three frozen strategies on several past windows.
Analysis only. This file contains no trading functions."""
import sys
import time
from datetime import datetime, time as dtime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import MetaTrader5 as mt5

from app.core.mt5_data import connect, load_watchlist, TIMEFRAMES
from app.analysis.indicators import ema, atr

LONDON = ZoneInfo("Europe/London")
UTC = timezone.utc
M15_NS = 15 * 60 * 10**9
H_NS = 3600 * 10**9
DAY_NS = 86400 * 10**9


def ns(series):
    return pd.DatetimeIndex(series).values.astype("datetime64[ns]").astype("int64")


def fetch_m15(symbol, count):
    mt5.symbol_select(symbol, True)
    rates = None
    for c in (count, int(count * 0.6), int(count * 0.35), 10000):
        for _ in range(10):
            rates = mt5.copy_rates_from_pos(symbol, TIMEFRAMES["M15"], 0, c)
            if rates is not None and len(rates) > 0:
                break
            time.sleep(0.5)
        if rates is not None and len(rates) > 0:
            break
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"No M15 history for {symbol}: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    return df.iloc[:-1].reset_index(drop=True)  # drop the candle still forming


def htf(m15, rule, dur):
    """Higher timeframe candles built from M15. Only COMPLETED candles are kept."""
    g = (m15.set_index("time").resample(rule, closed="left", label="left")
         .agg({"open": "first", "high": "max", "low": "min", "close": "last", "tick_volume": "sum"}).dropna().reset_index())
    if rule == "1D":
        from app.core.dailyfix import merge_sundays
        g = merge_sundays(g)
    g["avail"] = g["time"] + dur
    last_end = m15["time"].iloc[-1] + pd.Timedelta(minutes=15)
    return g[g["avail"] <= last_end].reset_index(drop=True)


# ---------------- Strategy A: trend pullback ----------------
def signals_A(m15, h1, h4, d1, m15_ns):
    e20, e50, a1 = ema(h1["close"], 20).to_numpy(), ema(h1["close"], 50).to_numpy(), atr(h1).to_numpy()
    o, h, l, c = (h1[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    f20, f50, f200 = (ema(h4["close"], n).to_numpy() for n in (20, 50, 200))
    h4_up, h4_dn = (f20 > f50) & (f50 > f200), (f20 < f50) & (f50 < f200)
    d_e50 = ema(d1["close"], 50).to_numpy()
    d_up, d_dn = d1["close"].to_numpy() > d_e50, d1["close"].to_numpy() < d_e50
    h1_av, h4_av, d1_av = ns(h1["avail"]), ns(h4["avail"]), ns(d1["avail"])
    k4 = np.searchsorted(h4_av, h1_av, side="right") - 1
    kd = np.searchsorted(d1_av, h1_av, side="right") - 1
    out = []
    for i in range(60, len(h1)):
        if k4[i] < 200 or kd[i] < 50 or not np.isfinite(a1[i]):
            continue
        up = h4_up[k4[i]] and d_up[kd[i]]
        dn = h4_dn[k4[i]] and d_dn[kd[i]]
        side = stop = None
        if up and l[i] <= e20[i] and c[i] > e50[i] and c[i] > o[i]:
            side, stop = "BUY", l[i] - 0.5 * a1[i]
        elif dn and h[i] >= e20[i] and c[i] < e50[i] and c[i] < o[i]:
            side, stop = "SELL", h[i] + 0.5 * a1[i]
        if side is None:
            continue
        idx = int(np.searchsorted(m15_ns, h1_av[i]))
        if idx >= len(m15_ns) - 1 or m15_ns[idx] - h1_av[i] > 2 * H_NS:
            continue
        out.append({"idx": idx, "dir": side, "stop": float(stop), "ref": float(a1[i]), "rmin": 0.3, "rmax": 4.0})
    return out


# ---------------- Strategy B: London opening range ----------------
def signals_B(m15, m15_ns, a15):
    h, l, c = (m15[x].to_numpy(float) for x in ("high", "low", "close"))
    n = len(m15)
    out = []
    for d in sorted(set(m15["time"].dt.date)):
        if d.weekday() >= 5:
            continue
        open_utc = datetime.combine(d, dtime(8, 0), tzinfo=LONDON).astimezone(UTC).replace(tzinfo=None)
        o_ns = pd.Timestamp(open_utc).value
        a = int(np.searchsorted(m15_ns, o_ns))
        b = int(np.searchsorted(m15_ns, o_ns + H_NS))
        if b - a != 4:
            continue
        hi, lo = h[a:b].max(), l[a:b].min()
        A = a15[b - 1]
        if not np.isfinite(A) or not (1 * A <= hi - lo <= 6 * A):
            continue
        end = int(np.searchsorted(m15_ns, o_ns + 4 * H_NS))
        for k in range(b, min(end, n - 1)):
            if m15_ns[k + 1] - m15_ns[k] != M15_NS:
                break
            side = stop = None
            if c[k] > hi:
                side, stop = "BUY", lo
            elif c[k] < lo:
                side, stop = "SELL", hi
            if side:
                out.append({"idx": k + 1, "dir": side, "stop": float(stop), "ref": float(A), "rmin": 0.5, "rmax": 8.0})
                break
    return out


# ---------------- Strategy C: previous-day sweep ----------------
def signals_C(m15, m15_ns, a15, d1):
    h, l, c = (m15[x].to_numpy(float) for x in ("high", "low", "close"))
    n = len(m15)
    d1_dates = list(d1["time"].dt.date)
    out = []
    for d in sorted(set(m15["time"].dt.date)):
        if d.weekday() >= 5:
            continue
        p = int(np.searchsorted(np.array(d1_dates, dtype="datetime64[D]"), np.datetime64(d, "D"))) - 1
        if p < 0:
            continue
        pdh, pdl = float(d1["high"].iloc[p]), float(d1["low"].iloc[p])
        day_ns = pd.Timestamp(d).value
        a = int(np.searchsorted(m15_ns, day_ns + 7 * H_NS))
        e = int(np.searchsorted(m15_ns, day_ns + 20 * H_NS))
        for k in range(a, min(e, n - 1)):
            A = a15[k]
            if not np.isfinite(A) or m15_ns[k + 1] - m15_ns[k] != M15_NS:
                continue
            if h[k] > pdh and c[k] < pdh:
                out.append({"idx": k + 1, "dir": "SELL", "stop": float(h[k] + 0.25 * A),
                            "ref": float(A), "rmin": 0.3, "rmax": 3.0})
                break
            if l[k] < pdl and c[k] > pdl:
                out.append({"idx": k + 1, "dir": "BUY", "stop": float(l[k] - 0.25 * A),
                            "ref": float(A), "rmin": 0.3, "rmax": 3.0})
                break
    return out


def simulate(direction, i, stop, target, o, hi, lo, cl, spread, slip, max_bars):
    """Fill at the open of candle i. Candles are BID prices: a sell is closed on the ask side.
    If a stop and a target are hit in the same candle, the stop counts (pessimistic)."""
    n = len(o)
    sell = direction == "SELL"
    risk = abs(o[i] - stop)
    if risk <= 0:
        return None
    fill = o[i] - slip if sell else o[i] + spread + slip
    last = min(i + max_bars, n - 1)
    for j in range(i, last + 1):
        if sell:
            hit_stop, hit_tp = hi[j] + spread >= stop, lo[j] + spread <= target
        else:
            hit_stop, hit_tp = lo[j] <= stop, hi[j] >= target
        if hit_stop:
            ex = stop + slip if sell else stop - slip
            return ((fill - ex) if sell else (ex - fill)) / risk, "stop", j
        if hit_tp:
            return ((fill - target) if sell else (target - fill)) / risk, "target", j
    ex = cl[last] + spread if sell else cl[last]
    return ((fill - ex) if sell else (ex - fill)) / risk, "timeout", last


def run_signals(sigs, m15, spread, slip, target_r):
    o, hi, lo, cl = (m15[x].to_numpy(float) for x in ("open", "high", "low", "close"))
    busy, out = -1, []
    for s in sorted(sigs, key=lambda x: x["idx"]):
        i = s["idx"]
        if i <= busy or i >= len(o) - 1:
            continue
        if not np.isfinite(s["ref"]):
            continue
        entry, stop = o[i], s["stop"]
        if (s["dir"] == "BUY" and stop >= entry) or (s["dir"] == "SELL" and stop <= entry):
            continue
        risk = abs(entry - stop)
        if not (s["rmin"] * s["ref"] <= risk <= s["rmax"] * s["ref"]):
            continue
        target = entry + target_r * risk if s["dir"] == "BUY" else entry - target_r * risk
        res = simulate(s["dir"], i, stop, target, o, hi, lo, cl, spread, slip, 192)
        if not res:
            continue
        busy = res[2]
        out.append({"time": m15["time"].iloc[i], "direction": s["dir"], "R": round(res[0], 3), "exit": res[1]})
    return out


def stats(rs):
    a = np.asarray(rs, dtype=float)
    n = len(a)
    if n == 0:
        return None
    w, l = a[a > 0], a[a < 0]
    pf = w.sum() / abs(l.sum()) if len(l) and l.sum() != 0 else float("inf")
    sd = a.std(ddof=1) if n > 1 else 0.0
    return {"n": n, "win": float((a > 0).mean() * 100), "avg": float(a.mean()),
            "ci": float(1.96 * sd / np.sqrt(n)) if n > 1 else 0.0, "pf": float(pf), "total": float(a.sum())}


def show(title, rs):
    s = stats(rs)
    if s is None:
        print(f"  {title:<22} no trades")
        return
    pf = "inf" if s["pf"] == float("inf") else f"{s['pf']:.2f}"
    print(f"  {title:<22} trades {s['n']:>4} | win {s['win']:>5.1f}% | avg {s['avg']:>+6.2f}R (+/-{s['ci']:.2f}) | "
          f"PF {pf:>5} | total {s['total']:>+7.1f}R")


NAMES = {"A": "A. Trend pullback", "B": "B. London opening range", "C": "C. Previous-day sweep"}


def main():
    args = sys.argv[1:]
    days, windows, cost, target_r, syms, k = 180, 3, 0.05, 2.0, [], 0
    while k < len(args):
        if args[k] == "--days":
            days = int(args[k + 1]); k += 2
        elif args[k] == "--windows":
            windows = int(args[k + 1]); k += 2
        elif args[k] == "--cost":
            cost = float(args[k + 1]); k += 2
        elif args[k] == "--target":
            target_r = float(args[k + 1]); k += 2
        else:
            syms.append(args[k].upper()); k += 1

    connect()
    items = load_watchlist()
    if syms:
        items = [i for i in items if i["name"] in syms]
    print(f"Strategy lab: {windows} window(s) of {days} days, target {target_r}R, cost {cost} x M15 ATR (spread), "
          f"half of that as slippage\n")
    rows, spans = [], []
    t_all = time.time()
    for item in items:
        sym = item["name"]
        t0 = time.time()
        print(f"[{sym}] loading M15 history ...", flush=True)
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
        h1 = htf(m15, "1h", pd.Timedelta(hours=1))
        h4 = htf(m15, "4h", pd.Timedelta(hours=4))
        d1 = htf(m15, "1D", pd.Timedelta(days=1))
        end_t = m15["time"].iloc[-1]
        spans.append((sym, m15["time"].iloc[0], end_t))
        end_ns = m15_ns[-1]
        sigs = {"A": signals_A(m15, h1, h4, d1, m15_ns),
                "B": signals_B(m15, m15_ns, a15),
                "C": signals_C(m15, m15_ns, a15, d1)}
        counts = []
        for key, sg in sigs.items():
            for t in run_signals(sg, m15, spread, slip, target_r):
                t_ns = pd.Timestamp(t["time"]).value
                w = int((end_ns - t_ns) // (days * DAY_NS))
                if w >= windows:
                    continue
                rows.append({"strategy": key, "symbol": sym, "window": w, **t})
            counts.append(f"{key}:{len(sg)}")
        print(f"   candidate signals {' '.join(counts)} | history from {m15['time'].iloc[0]:%Y-%m-%d} "
              f"| took {time.time() - t0:.0f}s", flush=True)
    mt5.shutdown()

    if not rows:
        print("\nNo trades found.")
        return
    df = pd.DataFrame(rows)
    Path(r".\data").mkdir(exist_ok=True)
    df.to_csv(r".\data\strategy_trades.csv", index=False)
    n_sym = df["symbol"].nunique()

    print("\n" + "=" * 86)
    print("RESULTS. R = multiples of the risk. Costs included. (+/-) is a rough 95% margin of error.")
    print("Window 0 is the most recent period, then one period further back each time.")
    print("=" * 86)
    for key in "ABC":
        d = df[df["strategy"] == key]
        print(f"\n{NAMES[key]}")
        for w in range(windows):
            show(f"window {w} ({'latest' if w == 0 else str(w * days) + 'd earlier'})", d[d["window"] == w]["R"])
        show("ALL WINDOWS", d["R"])
        print("  by symbol:")
        for sym, g in d.groupby("symbol"):
            show("   " + sym, g["R"])
        s = stats(d["R"])
        checks = [("at least 100 trades", s is not None and s["n"] >= 100)]
        per = []
        for w in range(windows):
            g = d[d["window"] == w]["R"]
            per.append(len(g) >= 10 and g.mean() > 0.10)
        checks.append((f"avg > +0.10R with 10+ trades in every window ({sum(per)}/{windows})", all(per)))
        checks.append(("profit factor >= 1.2 overall", s is not None and s["pf"] >= 1.2))
        pos = sum(1 for _, g in d.groupby("symbol") if g["R"].mean() > 0)
        checks.append((f"positive on more than half of the symbols ({pos}/{n_sym})", pos > n_sym / 2))
        print("  PASS CRITERIA:")
        for text, ok in checks:
            print(f"    [{'PASS' if ok else 'FAIL'}] {text}")
        print("  VERDICT:", "promising, needs forward testing" if all(ok for _, ok in checks) else "does NOT pass")

    print(f"\nTrades saved to .\\data\\strategy_trades.csv  (total time {time.time() - t_all:.0f}s)")
    print("\nHONEST WARNINGS")
    print("  - Three strategies were tested. One passing by luck is plausible, so a pass still needs a forward test.")
    print("  - News is ignored and costs are an assumption. Rerun with --cost 0.10 to see how fragile a result is.")
    print("  - Server time is treated as UTC. Check that it matches your broker if results look odd.")
    for sym, a, b in spans:
        print(f"  - {sym}: history used {a:%Y-%m-%d} to {b:%Y-%m-%d}")


if __name__ == "__main__":
    main()
