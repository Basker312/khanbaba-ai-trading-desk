import sys
from datetime import datetime, timezone

import MetaTrader5 as mt5

from app.core.mt5_data import connect, TIMEFRAMES

sym = sys.argv[1].upper() if len(sys.argv) > 1 else "XAGUSD"
connect()
mt5.symbol_select(sym, True)
print(f"History available for {sym} on this broker:")
for tf in ("M5", "M15", "H1", "H4", "D1"):
    rates = mt5.copy_rates_from_pos(sym, TIMEFRAMES[tf], 0, 1000000)
    if rates is None or len(rates) == 0:
        print(f"  {tf}: no data ({mt5.last_error()})")
        continue
    a = datetime.fromtimestamp(int(rates[0]["time"]), tz=timezone.utc)
    b = datetime.fromtimestamp(int(rates[-1]["time"]), tz=timezone.utc)
    print(f"  {tf}: {len(rates):>7} candles, {a:%Y-%m-%d} to {b:%Y-%m-%d} ({(b - a).days / 365.25:.1f} years)")
mt5.shutdown()
