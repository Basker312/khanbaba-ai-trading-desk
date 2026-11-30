import sys
from datetime import datetime, timezone

import MetaTrader5 as mt5
import pandas as pd

from app.core.mt5_data import connect, get_candles, get_price
from app.analysis.structure import analyze_structure

syms = [s.upper() for s in sys.argv[1:]] or ["BTCUSD", "XAUUSD"]
connect()
now = datetime.now(timezone.utc)
print(f"Now (UTC): {now:%Y-%m-%d %H:%M} {now:%A}")

for sym in syms:
    info = mt5.symbol_info(sym)
    print("\n" + "=" * 72)
    if info is None:
        print(sym, "not found at this broker")
        continue
    d = info.digits
    f = lambda v: f"{v:.{d}f}"
    print(f"{sym}  digits={d}  point={info.point}  contract size={info.trade_contract_size}")
    q = get_price(sym)
    if q:
        print(f"  LIVE  bid {f(q['bid'])}  ask {f(q['ask'])}  spread {f(q['ask'] - q['bid'])}  "
              f"(broker spread field: {info.spread} points)  last tick {q['time']:%Y-%m-%d %H:%M} UTC")
        if q["ask"] == q["bid"]:
            print("  NOTE: bid equals ask. The demo feed shows zero spread here; a live account would not.")
    else:
        print("  no live tick")

    dd = get_candles(sym, "D1", 6)
    dd["weekday"] = dd["time"].dt.day_name().str[:3]
    print("  LAST DAILY CANDLES (the last row is what MT5 calls the forming candle):")
    for _, r in dd.tail(4).iterrows():
        print(f"    {r['time']:%Y-%m-%d} {r['weekday']}  O {f(r['open'])}  H {f(r['high'])}  L {f(r['low'])}  C {f(r['close'])}")
    prev = dd.iloc[-2]
    last = dd.iloc[-1]
    print(f"  Dashboard 'Yesterday' today = {prev['time']:%Y-%m-%d} {prev['weekday']}: high {f(prev['high'])} low {f(prev['low'])}")
    if last["time"].date() < now.date():
        print(f"  PROBLEM: the last candle is {last['time']:%Y-%m-%d} ({last['weekday']}), not today.")
        print(f"           The true previous day is that last candle: high {f(last['high'])} low {f(last['low'])}")
    else:
        print("  OK: the last candle is today, so the second-last is the previous day.")

    m = get_candles(sym, "M15", 500).iloc[:-1].reset_index(drop=True)
    o, h, l, c = m["open"], m["high"], m["low"], m["close"]
    bad = {
        "high below low": int((h < l).sum()),
        "high below open/close": int((h < pd.concat([o, c], axis=1).max(axis=1)).sum()),
        "low above open/close": int((l > pd.concat([o, c], axis=1).min(axis=1)).sum()),
        "zero or negative price": int(((m[["open", "high", "low", "close"]] <= 0).any(axis=1)).sum()),
        "duplicate timestamps": int(m["time"].duplicated().sum()),
        "jump over 3% in 15 min": int((c.pct_change().abs() > 0.03).sum()),
    }
    gaps = m["time"].diff().dropna()
    odd = gaps[gaps != pd.Timedelta(minutes=15)]
    print("  M15 CANDLE CHECKS (last 500):")
    for k, v in bad.items():
        print(f"    {k:<26} {v}  {'OK' if v == 0 else 'LOOK AT THIS'}")
    print(f"    time gaps other than 15 min  {len(odd)}  (largest {odd.max() if len(odd) else 'none'}; weekends are normal)")
    if q:
        dev = abs(float(c.iloc[-1]) - q["bid"]) / q["bid"] * 100
        print(f"    last closed M15 vs live bid  {dev:.2f}% apart")

    h4 = get_candles(sym, "H4", 300).iloc[:-1].reset_index(drop=True)
    st = analyze_structure(h4)
    print("  H4 SWING LEVELS used by the dashboard:")
    for name, v in (("recent high", st["last_high"]), ("recent low", st["last_low"])):
        if v is None:
            print(f"    {name}: none")
            continue
        flag = ""
        if q and abs(v - q["bid"]) / q["bid"] > 0.20:
            flag = "   <-- SUSPICIOUS: more than 20% from the live price"
        print(f"    {name}: {f(v)}{flag}")
    print(f"    for comparison, lowest low / highest high of the last 40 H4 candles: {f(h4['low'].tail(40).min())} / {f(h4['high'].tail(40).max())}")

mt5.shutdown()
