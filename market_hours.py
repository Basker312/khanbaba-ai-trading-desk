import sys

import MetaTrader5 as mt5
import pandas as pd

from app.core.mt5_data import connect, TIMEFRAMES

syms = [s.upper() for s in sys.argv[1:]] or ["XAUUSD", "XAGUSD", "EURUSD", "XCUUSD", "BTCUSD"]
connect()
for sym in syms:
    mt5.symbol_select(sym, True)
    r = mt5.copy_rates_from_pos(sym, TIMEFRAMES["M15"], 0, 6000)
    print("\n" + sym)
    if r is None or len(r) == 0:
        print("  no data")
        continue
    df = pd.DataFrame(r)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    gap = df["time"].diff()
    idx = list(gap[gap >= pd.Timedelta(minutes=45)].index)
    if not idx:
        print("  no quiet periods of 45 minutes or more: this market runs without a break")
    for i in idx[-10:]:
        end = df["time"].iloc[i - 1] + pd.Timedelta(minutes=15)
        start = df["time"].iloc[i]
        print(f"  quiet from {end:%a %Y-%m-%d %H:%M} to {start:%a %Y-%m-%d %H:%M} UTC  ({start - end})")
mt5.shutdown()
