import sys

import MetaTrader5 as mt5

from app.core.mt5_data import connect, get_candles
from app.analysis.indicators import ema, rsi, atr, vwap_session
from app.analysis.structure import analyze_structure

symbol = sys.argv[1].upper() if len(sys.argv) > 1 else "XAUUSD"
connect()
d = mt5.symbol_info(symbol).digits
print(f"ANALYSIS: {symbol}   (analysis only, not a trade signal)\n")

biases = []
for tf in ["W1", "D1", "H4", "H1", "M15", "M5"]:
    try:
        df = get_candles(symbol, tf, 400)
    except RuntimeError:
        print(f"[{tf}] no data\n")
        continue
    df = df.iloc[:-1].reset_index(drop=True)  # drop the candle still forming
    close = df["close"]
    price = close.iloc[-1]

    e20, e50 = ema(close, 20).iloc[-1], ema(close, 50).iloc[-1]
    if len(df) >= 210:
        e200 = ema(close, 200).iloc[-1]
        if price > e20 > e50 > e200:
            align = "bullish alignment"
        elif price < e20 < e50 < e200:
            align = "bearish alignment"
        else:
            align = "mixed"
        e200_txt = f"{e200:.{d}f}"
    else:
        align, e200_txt = "n/a (too few candles)", "n/a"

    r = rsi(close).iloc[-1]
    a = atr(df).iloc[-1]
    vwap_txt = f"{vwap_session(df).iloc[-1]:.{d}f}" if tf in ("H1", "M15", "M5") else "-"
    st = analyze_structure(df)
    biases.append((tf, st["bias"]))

    print(f"[{tf}] close {price:.{d}f} | Structure: {st['bias']} ({st['pattern']}) | Event: {st['event']}")
    print(f"     EMA 20/50/200: {e20:.{d}f} / {e50:.{d}f} / {e200_txt}  -> {align}")
    print(f"     RSI {r:.1f} | ATR {a:.{d}f} | VWAP {vwap_txt}")
    if st["last_high"] is not None:
        print(f"     Last swing high {st['last_high']:.{d}f} | Last swing low {st['last_low']:.{d}f}")
    print()

print("BIAS BY TIMEFRAME:", "  ".join(f"{tf}:{b}" for tf, b in biases))
mt5.shutdown()
