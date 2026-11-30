"""Backtest: replays the live rules on past data, bar by bar, with no look-ahead.
Analysis only. This file contains no trading functions."""
import sys
import time
from datetime import timezone
from pathlib import Path

import numpy as np
import pandas as pd
import MetaTrader5 as mt5

from app.core.mt5_data import connect, load_watchlist, TIMEFRAMES
from app.analysis.indicators import atr, rsi
from app.analysis.structure import analyze_structure
from app.analysis.levels import equal_levels, find_fvgs
from app.analysis.sessions import get_report
from app.analysis.analyze import load_settings, dir_of

DUR = {"M5": pd.Timedelta(minutes=5), "M15": pd.Timedelta(minutes=15), "H1": pd.Timedelta(hours=1),
       "H4": pd.Timedelta(hours=4), "D1": pd.Timedelta(days=1), "W1": pd.Timedelta(days=7)}
MINUTES = {"M5": 5, "M15": 15, "H1": 60, "H4": 240, "D1": 1440, "W1": 10080}
WARM = {"M5": 300, "M15": 300, "H1": 300, "H4": 300, "D1": 300, "W1": 120}
UTC = timezone.utc


def fetch(symbol, tf, count):
    mt5.symbol_select(symbol, True)
    rates = None
    for _ in range(20):
        rates = mt5.copy_rates_from_pos(symbol, TIMEFRAMES[tf], 0, count)
        if rates is not None and len(rates) > 0:
            break
        time.sleep(0.5)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"No {tf} history for {symbol}: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    df = df.iloc[:-1].reset_index(drop=True)  # drop the candle still forming
    if tf == "D1":
        from app.core.dailyfix import merge_sundays
        df = merge_sundays(df)
    return df


def load_history(sym, days):
    h = {}
    for tf in ("M5", "M15", "H1", "H4", "D1", "W1", "MN1"):
        count = 60 if tf == "MN1" else int(days * 1440 / MINUTES[tf]) + WARM[tf]
        df = fetch(sym, tf, count)
        if tf == "MN1":
            end = (pd.DatetimeIndex(df["time"]) + pd.offsets.MonthBegin(1)).values
        else:
            end = (df["time"] + DUR[tf]).values
        h[tf] = {"df": df, "end": np.asarray(end, dtype="datetime64[ns]").astype("int64")}
    return h


def view(h, tf, T, n=300):
    """Only candles that were already CLOSED at time T."""
    d = h[tf]
    k = int(np.searchsorted(d["end"], T, side="right"))
    return d["df"].iloc[max(0, k - n):k].reset_index(drop=True)


def fvg_ok(g, direction, price, atr15, atr1h, st):
    mid = (g["top"] + g["bottom"]) / 2
    if direction == "BUY":
        side = mid <= price + 0.25 * atr15
        lim = st["H1"]["last_low"]
        extra = (g["bottom"] >= lim) if lim else True
    else:
        side = mid >= price - 0.25 * atr15
        lim = st["H1"]["last_high"]
        extra = (g["top"] <= lim) if lim else True
    return side and abs(mid - price) <= 2 * atr1h and extra


def evaluate(cat, h, T, price, settings):
    w, grades = settings["weights"], settings["grades"]
    V, st = {}, {}
    for tf in ("D1", "H4"):
        V[tf] = view(h, tf, T)
        if len(V[tf]) < 60:
            return None
        st[tf] = analyze_structure(V[tf])
    d1, h4 = dir_of(st["D1"]["bias"]), dir_of(st["H4"]["bias"])
    if d1 != h4 or d1 == "NEUTRAL":
        return None
    direction = d1

    now = pd.Timestamp(int(T), unit="ns").to_pydatetime().replace(tzinfo=UTC)
    sess = get_report(now)
    market_open = True if cat == "crypto" else sess["forex"]["open"]
    if not market_open:
        return None
    active = [n for n, x in sess["sessions"].items() if x["active"]]
    overlap = sess["overlap"]["active"]

    for tf in ("W1", "H1", "M15", "M5"):
        V[tf] = view(h, tf, T)
        if len(V[tf]) < (30 if tf == "W1" else 60):
            return None
        st[tf] = analyze_structure(V[tf])
    atrs = {tf: float(atr(V[tf]).iloc[-1]) for tf in V}
    if any((not np.isfinite(v)) or v <= 0 for v in atrs.values()):
        return None
    rsi_h1 = float(rsi(V["H1"]["close"]).iloc[-1])

    prev = {}
    mn = view(h, "MN1", T, 5)
    for key, frame in (("day", V["D1"]), ("week", V["W1"]), ("month", mn)):
        if len(frame):
            prev[key] = {"high": float(frame["high"].iloc[-1]), "low": float(frame["low"].iloc[-1])}
    if "day" not in prev:
        return None

    atr15, atr1h = atrs["M15"], atrs["H1"]
    want = "Bullish" if direction == "BUY" else "Bearish"
    zones = []
    for tf in ("H1", "M15"):
        for g in find_fvgs(V[tf], atrs[tf]):
            if g["type"] == want and fvg_ok(g, direction, price, atr15, atr1h, st):
                zones.append({**g, "tf": tf, "mid": (g["top"] + g["bottom"]) / 2})
    zones.sort(key=lambda z: abs(z["mid"] - price))
    zone = zones[0] if zones else None
    in_zone = bool(zone) and zone["bottom"] - 0.25 * atr15 <= price <= zone["top"] + 0.25 * atr15
    if not in_zone:
        return None  # the live rules would say WAIT, not enter
    entry = price

    m15 = st["M15"]
    if direction == "SELL":
        swing = m15["last_high"] if m15["last_high"] else entry + 2 * atr15
        stop = max(swing + 0.5 * atr15, entry + atr15)
    else:
        swing = m15["last_low"] if m15["last_low"] else entry - 2 * atr15
        stop = min(swing - 0.5 * atr15, entry - atr15)
    risk_dist = abs(stop - entry)

    eq_h1 = equal_levels(V["H1"], atrs["H1"])
    side = "low" if direction == "SELL" else "high"
    cand = []
    for label, key in (("Prev day", "day"), ("Prev week", "week"), ("Prev month", "month")):
        if key in prev:
            cand.append((f"{label} {side}", prev[key][side]))
    cand.append(("H1 swing " + side, st["H1"]["last_" + side]))
    cand.append(("H4 swing " + side, st["H4"]["last_" + side]))
    for e in eq_h1[side]:
        if not e["swept"]:
            cand.append((f"Equal {side}s (H1)", e["level"]))
    cand = [(n, float(v)) for n, v in cand if v is not None]
    if direction == "SELL":
        cand = [c for c in cand if c[1] <= entry - risk_dist]
    else:
        cand = [c for c in cand if c[1] >= entry + risk_dist]
    targets = []
    for label, lvl in sorted(cand, key=lambda c: abs(c[1] - entry)):
        if all(abs(lvl - t[1]) > 0.25 * atr1h for t in targets):
            targets.append((label, lvl))
        if len(targets) == 3:
            break
    if not targets:
        return None  # no real target level means R is 0, so a blocker
    rr = abs(targets[-1][1] - entry) / risk_dist
    if rr < 1.5:
        return None

    recent = V["M15"].iloc[-64:]
    last_close = float(V["M15"]["close"].iloc[-1])
    pdp = prev["day"]
    if direction == "SELL":
        swept = bool((recent["high"] > pdp["high"]).any()) and last_close < pdp["high"]
    else:
        swept = bool((recent["low"] < pdp["low"]).any()) and last_close > pdp["low"]
    opp = "high" if direction == "SELL" else "low"
    if any(e["swept"] for e in eq_h1[opp]):
        swept = True

    hi, lo = st["H4"]["last_high"], st["H4"]["last_low"]
    pd_ok = False
    if hi and lo:
        mid = (hi + lo) / 2
        pd_ok = price > mid if direction == "SELL" else price < mid

    frac = {}
    h1_dir = dir_of(st["H1"]["bias"])
    frac["structure"] = 1.0 if h1_dir == direction else (0.4 if h1_dir == "NEUTRAL" else 0.0)
    htf_count = sum(dir_of(st[tf]["bias"]) == direction for tf in ("W1", "D1", "H4"))
    if htf_count < 2:
        return None
    frac["htf"] = htf_count / 3
    frac["liquidity"] = (0.5 if swept else 0) + 0.5
    frac["entry"] = (2 / 3) * 1.0 + (1 / 3) * (1.0 if pd_ok else 0.0)
    m15_ok = dir_of(st["M15"]["bias"]) == direction
    m5_ok = dir_of(st["M5"]["bias"]) == direction
    rsi_ok = rsi_h1 > 30 if direction == "SELL" else rsi_h1 < 70
    frac["confirmation"] = (8 if m15_ok else 0) / 15 + (4 if m5_ok else 0) / 15 + (3 if rsi_ok else 0) / 15
    if overlap:
        frac["session"] = 1.0
    elif "London" in active or "New York" in active:
        frac["session"] = 0.6
    elif "Asian" in active:
        frac["session"] = 0.3
    else:
        frac["session"] = 0.0
    frac["rr"] = 1.0 if rr >= 3 else 0.7 if rr >= 2 else 0.4
    frac["news"] = 0.0  # news is not verified, so no points, same as the live engine

    score = round(sum(frac[k] * w[k] for k in frac), 1)
    conf_pts = frac["confirmation"] * w["confirmation"]
    live_setup = score >= grades["B"] and conf_pts >= 0.5 * w["confirmation"]
    return {"direction": direction, "entry": entry, "stop": stop, "tp_first": targets[0][1],
            "tp_far": targets[-1][1], "rr": rr, "score": score, "live_setup": live_setup,
            "overlap": overlap, "session": "/".join(active) or "none"}


def simulate(direction, i, stop, target, o, hi, lo, cl, spread, slip, max_bars):
    """Fill at the open of candle i. Candles are BID prices: a sell is closed on the ask
    side (bid + spread). If a stop and a target hit in the same candle, the stop counts."""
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


def stats(rs):
    if not len(rs):
        return None
    a = np.array(rs, dtype=float)
    wins, losses = a[a > 0], a[a < 0]
    pf = wins.sum() / abs(losses.sum()) if len(losses) and losses.sum() != 0 else float("inf")
    eq = np.cumsum(a)
    peak = np.maximum.accumulate(np.concatenate(([0.0], eq)))[1:]
    return {"n": len(a), "win": float((a > 0).mean() * 100), "avg": float(a.mean()),
            "pf": float(pf), "total": float(a.sum()), "dd": float((peak - eq).max())}


def show(title, rs):
    s = stats(rs)
    if s is None:
        print(f"  {title:<28} no trades")
        return
    pf = "inf" if s["pf"] == float("inf") else f"{s['pf']:.2f}"
    print(f"  {title:<28} trades {s['n']:>4} | win {s['win']:>5.1f}% | avg {s['avg']:>+6.2f}R | "
          f"PF {pf:>5} | total {s['total']:>+7.1f}R | max drawdown {s['dd']:.1f}R")


def main():
    args = sys.argv[1:]
    days, cost, step_h, syms, k, skip = 90, 0.05, 1, [], 0, 0
    while k < len(args):
        if args[k] == "--days":
            days = int(args[k + 1]); k += 2
        elif args[k] == "--cost":
            cost = float(args[k + 1]); k += 2
        elif args[k] == "--skip":
            skip = int(args[k + 1]); k += 2
        elif args[k] == "--step":
            step_h = int(args[k + 1]); k += 2
        else:
            syms.append(args[k].upper()); k += 1

    connect()
    settings = load_settings()
    items = load_watchlist()
    if syms:
        items = [i for i in items if i["name"] in syms]
    all_trades, t_start = [], time.time()
    print(f"Backtest: last {days} days, cost = {cost} x median M15 ATR as spread (slippage half of that), "
          f"evaluating every {step_h}h\n")

    for item in items:
        sym, cat = item["name"], item["category"]
        t0 = time.time()
        print(f"[{sym}] loading history (the first run can be slow) ...", flush=True)
        try:
            h = load_history(sym, days + skip)
        except Exception as e:
            print(f"   skipped: {e}")
            continue
        info = mt5.symbol_info(sym)
        m15 = h["M15"]["df"]
        o, hi, lo, cl = (m15[c].to_numpy(dtype=float) for c in ("open", "high", "low", "close"))
        med_atr = float(atr(m15).median())
        spread = max(info.spread * info.point, cost * med_atr)
        slip = 0.5 * cost * med_atr
        end_t = m15["time"].iloc[-1] - pd.Timedelta(days=skip)
        start = end_t - pd.Timedelta(days=days)
        times_ns = m15["time"].values.astype("datetime64[ns]").astype("int64")
        cand = [i for i in range(len(m15))
                if start <= m15["time"].iloc[i] <= end_t and m15["time"].iloc[i].minute == 0
                and m15["time"].iloc[i].hour % step_h == 0]
        busy, errors, n_sig = -1, 0, 0
        for c_no, i in enumerate(cand):
            if i <= busy:
                continue
            try:
                sig = evaluate(cat, h, int(times_ns[i]), float(o[i]), settings)
            except Exception as e:
                errors += 1
                if errors == 1:
                    print(f"   (an evaluation error occurred, first one: {e})")
                continue
            if not sig:
                continue
            far = simulate(sig["direction"], i, sig["stop"], sig["tp_far"], o, hi, lo, cl, spread, slip, 192)
            near = simulate(sig["direction"], i, sig["stop"], sig["tp_first"], o, hi, lo, cl, spread, slip, 192)
            if not far or not near:
                continue
            busy = max(far[2], near[2])
            n_sig += 1
            all_trades.append({"symbol": sym, "time": m15["time"].iloc[i], "direction": sig["direction"],
                               "score": sig["score"], "live_setup": sig["live_setup"], "session": sig["session"],
                               "entry": sig["entry"], "stop": sig["stop"], "tp_first": sig["tp_first"],
                               "tp_far": sig["tp_far"], "plan_rr": round(sig["rr"], 2),
                               "R_far": round(far[0], 3), "exit_far": far[1],
                               "R_near": round(near[0], 3), "exit_near": near[1]})
        print(f"   {n_sig} signals, spread used {spread:.{info.digits}f}, took {time.time() - t0:.0f}s", flush=True)

    mt5.shutdown()
    if not all_trades:
        print("\nNo signals were found in this period. That is a result too.")
        return
    df = pd.DataFrame(all_trades)
    Path(r".\data").mkdir(exist_ok=True)
    df.to_csv(rf".\data\backtest_trades_skip{skip}.csv", index=False)

    print("\n" + "=" * 78)
    print("RESULTS (R = multiples of the risk. Costs are included.)")
    print("A signal = Daily+4H agree, price inside an entry zone, R>=1.5, market open.")
    print("=" * 78)
    print("\nALL SIGNALS")
    show("Exit at FARTHEST real target", df["R_far"])
    show("Exit at NEAREST real target", df["R_near"])
    live = df[df["live_setup"]]
    print("\nONLY SIGNALS THE LIVE RULES WOULD CALL A SETUP (score >= 70 and confirmed)")
    show("Exit at FARTHEST real target", live["R_far"])
    show("Exit at NEAREST real target", live["R_near"])
    print("\nBY SCORE (farthest-target exit): does a higher score mean better results?")
    for lo_s, hi_s, name in ((0, 60, "score below 60"), (60, 70, "score 60 to 69.9"),
                             (70, 80, "score 70 to 79.9"), (80, 101, "score 80 and above")):
        show(name, df[(df["score"] >= lo_s) & (df["score"] < hi_s)]["R_far"])
    print("\nBY SYMBOL (farthest-target exit)")
    for sym, g in df.groupby("symbol"):
        show(sym, g["R_far"])
    print("\nBY DIRECTION (farthest-target exit)")
    for d, g in df.groupby("direction"):
        show(d, g["R_far"])
    print("\nHOW TRADES ENDED (farthest target): " +
          ", ".join(f"{k} {v}" for k, v in df["exit_far"].value_counts().items()))
    print(f"\nEvery trade was saved to .\\data\\backtest_trades_skipN.csv  (total time {time.time() - t_start:.0f}s)")
    n = len(df)
    print("\nHONEST WARNINGS")
    if n < 100:
        print(f"  - Only {n} trades. Under about 100 trades, results are mostly luck. Do not trust them.")
    print("  - One short period and one market mood. A result here may not repeat.")
    print("  - News is ignored and costs are an assumption. Real Exness costs may differ.")
    print("  - The rules were adjusted while looking at recent charts, so this is not a clean out-of-sample test.")


main()
