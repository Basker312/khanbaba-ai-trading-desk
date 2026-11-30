"""One-off update of the trend forward test, or a preview of what it would have logged. Analysis only."""
import sys

import MetaTrader5 as mt5
import pandas as pd

from app.analysis import trend
from app.core import trendfeed
from app.core.mt5_data import connect


def main():
    args = sys.argv[1:]
    connect()
    if args and args[0] == "--preview":
        since = pd.Timestamp(args[1] if len(args) > 1 else "2026-01-01")
        print(f"PREVIEW: what the frozen rules would have logged since {since:%Y-%m-%d} (nothing is saved)\n")
        total = 0
        for sym in trendfeed.MARKETS:
            try:
                df, sp, dg = trendfeed.fetch(sym)
            except Exception as e:
                print(f"{sym:<7} skipped: {e}")
                continue
            idx = df.index[df["time"] >= since]
            start_i = int(idx[0]) if len(idx) else len(df)
            for t in trend.replay(df, sp, start_i=start_i):
                total += 1
                end = "still open" if t["status"] == "open" else f"{t['reason']} on {t['exit_time']:%Y-%m-%d}"
                print(f"{sym:<7} {t['side']:<4} signal {t['signal_time']:%Y-%m-%d} entry {t['entry']:.{dg}f} "
                      f"stop {t['stop']:.{dg}f} -> {end}, net {t['gross_R'] - t['cost_R']:+.2f}R")
        print(f"\n{total} trades in this preview")
    else:
        r = trendfeed.update_all()
        print("Trend feed updated:", r)
    mt5.shutdown()


main()
