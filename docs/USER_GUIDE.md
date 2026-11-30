# User guide

## The screen

- **Header**: connection status (MT5, data), five clocks, navigation.
- **Selection bar**: search the symbol list, choose a timeframe, press **Analyze**. **Auto-scan** keeps the selected symbol up to date.
- **Watchlist** (left): live prices and the decision state of every market. Click a row to select it. The category buttons filter the list. Use "+ Add to watchlist" for other symbols.
- **Decision box** (top centre): the state, the setup score gauge, the D1 and H4 bias and the main reason in one line.
- **Chart**: the buttons above it switch EMA, VWAP, volume, RSI, levels, entry/stop/targets, and the FVG, OB and liquidity overlays. OB means an order-block *candidate*, not a confirmed institutional level.
- **Right column**: Fundamental intelligence, the Trade plan and the assistant.
- **Lower tabs**: Technical Analysis, Fundamentals, Scanner, Trade Journal, Alerts, Market Trend.

## The decision states

| State | Meaning |
|---|---|
| READY | All checks passed and entry is confirmed. Check the news, then place any trade yourself. |
| NEAR | Direction and entry zone known, confirmation missing. Do not enter. |
| WATCH | Developing, not close. |
| NO TRADE | Conflicting, invalid or incomplete. This is the normal state most of the time. |
| DATA ERROR | Essential data is missing or old. No decision is made. |

## Placing a trade (by hand)

1. Only on READY: read the **Trade plan**: entry, stop, targets, size.
2. Check an economic calendar. The news gate blocks entries around high-impact events for the market's currencies, but it relies on public feeds; if it says NOT VERIFIED, check yourself.
3. In MetaTrader 5 on the demo account press F9, enter symbol, volume, stop loss and take profit exactly as shown, and click Buy or Sell yourself. MT5 takes one take profit per order.
4. Log it with "I placed it in MT5" (or in the Trade Journal tab) and close it there with the exit price when it ends.

## Other tabs

- **Trade Journal**: log trades, close them (the result is calculated in R), attach screenshots, see win rate, average R, profit factor and drawdown by symbol, session and source. Statistics mean little under about 100 closed trades.
- **Alerts**: a price level for the selected symbol. A banner and a beep appear on any tab when it is reached. Alerts only notify; they never trade.
- **Market Trend**: weekly, daily and 4H bias per market, plus the paper breakout forward test.
- **Fundamentals**: news risk, the next calendar events (Pakistan time), the latest official statements, what drives the market and the status of every feed. The fundamental bias is deliberately **NOT VERIFIED**: the feeds do not say whether news is bullish or bearish.
- **Assistant**: answers only from this app's own data ("Analyze Gold", "Why NO TRADE?", "Compare BTC and ETH", "Is there high-impact news today?"). It does not predict prices.

## Settings you may want to change

- `config/settings.json`: risk percent, optional balance override, score weights, grade cut-offs, news window (`news_before_min`, `news_after_min`, `news_ahead_min`).
- `config/sessions.json`: session hours and the display time zone (default Asia/Karachi).
- `config/market_hours.json`: weekly open/close and daily breaks per category.
- `config/watchlist.json`: the symbols (also editable from the page).
- `config/sources.json`: the news feeds.
