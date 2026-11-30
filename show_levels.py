import sys

import MetaTrader5 as mt5

from app.core.mt5_data import connect, get_candles, get_price
from app.analysis.indicators import atr
from app.analysis.levels import prior_levels, equal_levels, find_fvgs

symbol = sys.argv[1].upper() if len(sys.argv) > 1 else "XAUUSD"
connect()
d = mt5.symbol_info(symbol).digits
price = get_price(symbol)["bid"]
print(f"LEVELS: {symbol}   price now {price:.{d}f}   (analysis only)\n")

print("PREVIOUS HIGHS AND LOWS")
for tf, label in [("D1", "Day"), ("W1", "Week"), ("MN1", "Month")]:
    p = prior_levels(get_candles(symbol, tf, 10))
    if p:
        print(f"  Prev {label:<6} high {p['high']:.{d}f}  low {p['low']:.{d}f}   ({p['time']:%Y-%m-%d})")

for tf in ["H4", "H1", "M15"]:
    df = get_candles(symbol, tf, 400).iloc[:-1].reset_index(drop=True)
    a = float(atr(df).iloc[-1])
    eq = equal_levels(df, a)
    fvgs = sorted(find_fvgs(df, a), key=lambda g: abs((g["top"] + g["bottom"]) / 2 - price))[:3]
    print(f"\n[{tf}]  ATR {a:.{d}f}")
    for kind, name in (("high", "Equal highs"), ("low", "Equal lows")):
        rows = eq[kind]
        if not rows:
            print(f"  {name}: none")
        for r in rows:
            state = "already swept" if r["swept"] else "NOT swept yet"
            print(f"  {name}: {r['level']:.{d}f}  ({r['touches']} touches, {state})")
    if not fvgs:
        print("  Open fair value gaps: none nearby")
    for g in fvgs:
        print(f"  Open {g['type']} FVG: {g['bottom']:.{d}f} to {g['top']:.{d}f}  (formed {g['time']:%m-%d %H:%M})")

mt5.shutdown()
