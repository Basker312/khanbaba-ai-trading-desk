"""Read-only MT5 data access. Contains no trading functions."""
import json
import time
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

TIMEFRAMES = {
    "M1": mt5.TIMEFRAME_M1, "M5": mt5.TIMEFRAME_M5, "M15": mt5.TIMEFRAME_M15, "M30": mt5.TIMEFRAME_M30,
    "H1": mt5.TIMEFRAME_H1, "H4": mt5.TIMEFRAME_H4,
    "D1": mt5.TIMEFRAME_D1, "W1": mt5.TIMEFRAME_W1, "MN1": mt5.TIMEFRAME_MN1,
}

WATCHLIST_FILE = Path(__file__).resolve().parents[2] / "config" / "watchlist.json"


TERMINAL_FILE = Path(__file__).resolve().parents[2] / "config" / "terminal.json"


def _terminal_path():
    """Optional: config/terminal.json can name one MT5 terminal (the path to terminal64.exe)."""
    try:
        data = json.loads(TERMINAL_FILE.read_text(encoding="utf-8-sig"))
        return str(data.get("path") or "").strip() or None
    except Exception:
        return None


def connect():
    path = _terminal_path()
    ok = mt5.initialize(path=path) if path else mt5.initialize()
    if not ok:
        raise RuntimeError(f"MT5 failed to start: {mt5.last_error()}")
    acc = mt5.account_info()
    if acc is None:
        mt5.shutdown()
        raise RuntimeError("MT5 is open but not logged in to an account. Log in to a DEMO account first.")
    if acc.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        mt5.shutdown()
        raise RuntimeError("Account is not DEMO. Stopping for safety.")
    return acc


def load_watchlist(name="Main"):
    data = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8-sig"))
    return data["watchlists"][name]


def get_candles(symbol, timeframe="M15", count=300):
    mt5.symbol_select(symbol, True)
    rates = None
    for _ in range(10):
        rates = mt5.copy_rates_from_pos(symbol, TIMEFRAMES[timeframe], 0, count)
        if rates is not None and len(rates) > 0:
            break
        time.sleep(0.3)
    if rates is None or len(rates) == 0:
        raise RuntimeError(f"No data for {symbol} {timeframe}: {mt5.last_error()}")
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")
    if timeframe == "D1":
        from app.core.dailyfix import merge_sundays
        df = merge_sundays(df)
    return df


def get_price(symbol, retries=10):
    """Return the latest bid/ask, waiting briefly if MT5 is still subscribing."""
    mt5.symbol_select(symbol, True)
    for _ in range(retries):
        tick = mt5.symbol_info_tick(symbol)
        if tick is not None and tick.time != 0:
            return {"bid": tick.bid, "ask": tick.ask,
                    "time": pd.to_datetime(tick.time, unit="s")}
        time.sleep(0.5)
    return None
