"""Checks that the forward-test engine reproduces the backtest (completed daily candles only)."""
import MetaTrader5 as mt5

from app.analysis import trend
from app.core import trendfeed
from app.core.mt5_data import connect

# trade count and average net R printed by run_trend.py
EXPECT = {"EURUSD": (232, 1.083), "GBPUSD": (153, -0.204), "USDJPY": (240, 7.225), "AUDUSD": (142, 0.063),
          "XAUUSD": (51, 0.506), "XAGUSD": (58, 0.100), "BTCUSD": (47, 1.576)}

connect()
all_ok = True
print(f"{'Market':<8}{'trades':>8}{'expected':>10}{'avg net R':>12}{'expected':>10}   result")
for sym, (n_exp, avg_exp) in EXPECT.items():
    try:
        df, sp, dg = trendfeed.fetch(sym)
    except Exception as e:
        print(f"{sym:<8} skipped: {e}")
        all_ok = False
        continue
    done = df.iloc[:-1].reset_index(drop=True)
    tr = trend.replay(done, sp)
    rs = [t["gross_R"] - t["cost_R"] for t in tr]
    avg = sum(rs) / len(rs) if rs else 0.0
    ok = abs(len(tr) - n_exp) <= 2 and abs(avg - avg_exp) <= 0.05 + 0.02 * abs(avg_exp)
    all_ok = all_ok and ok
    print(f"{sym:<8}{len(tr):>8}{n_exp:>10}{avg:>+12.3f}{avg_exp:>+10.3f}   {'MATCH' if ok else 'DIFFERENT'}")
mt5.shutdown()
print("\nThe forward-test engine reproduces the backtest." if all_ok else
      "\nSomething differs. Paste this table: do NOT trust the feed until it is explained.")
print("(Small differences are normal if new daily candles arrived since the backtest, or the broker spread changed.)")
