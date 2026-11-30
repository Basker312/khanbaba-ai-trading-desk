# Development status

Last updated 2026-11-30. Python 3.14, Windows 11, Exness demo account (MT5).

## Verified by the author

- The automated tests pass (about 110, no MetaTrader terminal needed).
- On the author's PC: connection to a demo account, live prices, the Desk layout, the watchlist, the chart with EMA, volume, RSI, key levels and the FVG and OB overlays, the session timeline, the Technical Analysis and Scanner tabs, the Fundamentals card.
- Feeds: the Federal Reserve, ECB, Bank of England and BLS feeds and the weekly calendar were readable (8 of 8) after installing `truststore`. The BLS release-calendar file answered HTTP 403 and is switched off.
- The calendar's time for the US jobs report matched the BLS schedule.

## Implemented, not yet confirmed end to end

- Trade journal dialogs, price alerts, the Market Trend tab and the assistant's answers.
- The Telegram alert bot (code and unit tests only; it could not be tested because the author's network blocked Telegram).
- Copper trading hours were read from about two months of history; summer hours are unverified.

## Not built (on purpose or not yet)

- Order execution of any kind: by design.
- A drawing tool on the chart.
- A fundamental direction (bullish or bearish) from news: no verified source, so it says NOT VERIFIED.
- Mac or Linux support (the MetaTrader5 Python package is Windows only).

## Backtest results (Exness demo data, costs included, news ignored)

- **Built-in dashboard rules**, 5 markets: last 180 days 184 trades, average +0.09R (profit factor 1.11); the 180 days before that 130 trades, average -0.25R (profit factor 0.71). The score did not predict results.
- **Three intraday strategies** (trend pullback, London opening range, previous-day sweep): none passed the criteria set in advance, at normal or doubled costs. On silver over about 10 years: -0.07R, -0.10R and -0.16R average.
- **Two swing strategies** on silver over about 10 years: about 0.00R and +0.03R (98 trades): not distinguishable from zero.
- **Daily breakout trend following** (55-day breakout, 2 x ATR stop, 20-day exit), 7 markets, long history: the full-history number is inflated by a few early-1970s trades. Since 2000: 627 trades, +0.19R average (95% margin about 0.24R), profit factor 1.30, 6 years below a previous peak and a losing streak of 23 trades. The profit came from about ten big trades. Swap costs are not included.

Caveats: costs are assumed, one broker, the rules were adjusted while looking at recent charts, and a pass on any of these would still have needed a forward test. The Trend tab runs a paper forward test of the breakout rule so it can be judged on future data.
