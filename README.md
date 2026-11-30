# KHANBABA AI Trading Desk

A local market-analysis dashboard for **MetaTrader 5** on Windows. It reads prices from your own **demo account**, runs a rule-based multi-timeframe analysis, shows the result in your browser and keeps a trade journal. **It never places trades.**

> **Read this first**
> - This is not financial advice and not a signal service. Trading can lose money.
> - **No strategy in this project has shown a proven edge.** Backtests on Exness demo data of the built-in rules and of five other strategy families did not pass the tests that were set in advance. See [docs/DEVELOPMENT_STATUS.md](docs/DEVELOPMENT_STATUS.md). Treat every output as a checklist result, not a prediction.
> - Demo accounts only: the program refuses to run on a live account.
> - Not affiliated with or endorsed by MetaQuotes, Exness, TradingView or any data or news source it reads.

## What it does

- **The Desk** (home page, `http://127.0.0.1:8000`): symbol search, categories, timeframes M1 to W1, a live watchlist, a compact decision box with a score gauge, and a chart with EMA, VWAP, volume, RSI, key levels, entry/stop/targets and optional fair value gap, order-block *candidate* and liquidity overlays.
- **One decision state** everywhere: READY, NEAR, WATCH, NO TRADE or DATA ERROR, computed once by the analysis engine.
- **Sessions and market hours** in Pakistan time (changeable), daylight-saving aware, with separate hours for forex, metals, copper and crypto.
- **News gate and fundamentals** from public feeds: Federal Reserve, ECB, Bank of England, US BLS, plus an unofficial weekly calendar. Anything without a source says NOT VERIFIED.
- **Trade ticket** showing what to type into MT5, with position size from your broker's own contract specifications.
- **Trade journal** (SQLite), **price alerts**, a **breakout forward test** (paper only), a **rule-based assistant** and command-line **backtest tools**.
- The older **classic page** at `/classic`.

## Install and run (Windows 10/11, 64-bit)

You need Python 3.14 (64-bit, with "Add python.exe to PATH" ticked), MetaTrader 5 installed and logged in to a **demo** account, and internet access (the chart library and the news feeds come from the web).

1. Download the zip (or `git clone` this repository) and extract it.
2. Double-click `INSTALL.bat`. It creates a private Python environment, installs the libraries and runs the self-tests.
3. Open MetaTrader 5 and log in to a demo account.
4. Double-click `START_TRADING_DESK.bat`. Your browser opens `http://127.0.0.1:8000`. Keep the black window open; press Ctrl+C in it to stop.

Manual install:


Other brokers name symbols differently (for example `EURUSDm`). Pick yours from the symbol list and press "+ Add to watchlist".

## Documentation

- [User guide](docs/USER_GUIDE.md): how to read the screen and use each tab.
- [Architecture](docs/ARCHITECTURE.md): how it is built.
- [Contributing and updating](docs/CONTRIBUTING.md): how to change it, test it and send changes back.
- [Security](docs/SECURITY.md): what it will and will not do.
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Development status](docs/DEVELOPMENT_STATUS.md): what is verified, what is not, and the backtest results.

## Tests

The tests need no MetaTrader terminal (the `MetaTrader5` Python package must be installed, which works on Windows only). One test scans the whole project and fails if any file contains order-sending code.

## Data sources

Federal Reserve, ECB and Bank of England press feeds, the US Bureau of Labor Statistics latest-numbers feed (all published by the institutions), and an unofficial public copy of a weekly economic calendar. The feeds are read at most every 15 to 360 minutes. Each source has its own terms: check them before redistributing the app widely. Sources are listed in `config/sources.json` and can be changed.

## License

See the `LICENSE` file. If there is none, all rights stay with the author until one is added.
