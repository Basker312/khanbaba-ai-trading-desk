"""Updates the trend forward test: reads daily candles from MT5 (read-only) and logs what the frozen rules do."""
import time
from contextlib import nullcontext

import MetaTrader5 as mt5
import pandas as pd

from app.analysis import trend
from app.core import trenddb
from app.core.dailyfix import merge_sundays
from app.core.mt5_data import TIMEFRAMES

MARKETS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD", "XAGUSD", "BTCUSD"]


def fetch(sym):
    """Daily candles INCLUDING the forming day (its open is the entry price after a signal)."""
    info = mt5.symbol_info(sym)
    if info is None:
        raise RuntimeError("not found at this broker")
    mt5.symbol_select(sym, True)
    rates = None
    for _ in range(10):
        rates = mt5.copy_rates_from_pos(sym, TIMEFRAMES["D1"], 0, 100000)
        if rates is not None and len(rates) > 0:
            break
        time.sleep(0.5)
    if rates is None or len(rates) == 0:
        raise RuntimeError("no daily data")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    return merge_sundays(df), info.spread * info.point, info.digits


def process(sym, df, spread_px, digits, start_ts):
    idx = df.index[df["time"] >= start_ts]
    start_i = int(idx[0]) if len(idx) else len(df)
    trades = trend.replay(df, spread_px, start_i=start_i)
    new = 0
    for t in trades:
        t["symbol"] = sym
        if trenddb.upsert(t):
            new += 1
    entry = {"symbol": sym, "digits": int(digits), "position": None, "history_from": str(df["time"].iloc[0])[:10]}
    w = trend.watch_levels(df)
    if w:
        entry.update(w)
    for t in trades:
        if t["status"] == "open":
            entry["position"] = t["side"]
    return new, entry


def update_all(lock=None, ensure=None):
    start = trenddb.get_start()
    start_ts = pd.Timestamp(start)
    markets, errors, new_total = [], [], 0
    for sym in MARKETS:
        try:
            with (lock if lock is not None else nullcontext()):
                if ensure:
                    ensure()
                df, sp, dg = fetch(sym)
            new, entry = process(sym, df, sp, dg, start_ts)
            new_total += new
            markets.append(entry)
        except Exception as e:
            errors.append(sym + ": " + str(e)[:100])
    trenddb.write_status({"start_date": start, "markets": markets, "errors": errors, "new_trades": new_total})
    return {"start_date": start, "markets": len(markets), "errors": errors, "new_trades": new_total}
