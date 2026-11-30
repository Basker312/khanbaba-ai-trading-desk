from app.core.mt5_data import connect, load_watchlist, get_price, get_candles

acc = connect()
print("Connected:", acc.server, "| DEMO | balance:", acc.balance, acc.currency)
print()
print(f"{'Symbol':<10}{'Category':<11}{'Bid':>12}{'Ask':>12}   Last tick (UTC)   Candles (H1)")
for item in load_watchlist():
    sym = item["name"]
    price = get_price(sym)
    if price is None:
        print(f"{sym:<10}{item['category']:<11}  no price")
        continue
    n = len(get_candles(sym, "H1", 300))
    print(f"{sym:<10}{item['category']:<11}{price['bid']:>12}{price['ask']:>12}   {price['time']:%m-%d %H:%M}        {n}")
