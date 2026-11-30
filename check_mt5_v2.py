import MetaTrader5 as mt5
from datetime import datetime, timezone

# Read-only check. No trading functions.
if not mt5.initialize():
    print("MT5 failed to start:", mt5.last_error())
    raise SystemExit(1)

acc = mt5.account_info()
print("Server:", acc.server, "| Currency:", acc.currency,
      "| Mode:", "DEMO" if acc.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else "NOT DEMO - stop!")

keywords = ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY", "AUDUSD", "USDCAD", "NZDUSD",
            "XAU", "XAG", "BTC", "ETH", "XCU", "COPPER"]
all_symbols = [s.name for s in mt5.symbols_get()]
print("\nSymbol names found:")
for k in keywords:
    matches = [n for n in all_symbols if k in n.upper()]
    print(f"  {k}: {matches[:8] if matches else 'none'}")

print("\nFreshness check:")
now = datetime.now(timezone.utc)
for k in ["EURUSD", "XAU", "XAG", "BTC"]:
    matches = [n for n in all_symbols if k in n.upper()]
    if not matches:
        continue
    s = matches[0]
    mt5.symbol_select(s, True)
    tick = mt5.symbol_info_tick(s)
    if tick is None or tick.time == 0:
        print(f"  {s}: no tick data")
        continue
    last = datetime.fromtimestamp(tick.time, tz=timezone.utc)
    age_min = (now - last).total_seconds() / 60
    print(f"  {s}: last tick {last:%Y-%m-%d %H:%M} (server clock), about {age_min:.0f} min ago")

mt5.shutdown()
