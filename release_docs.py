"""Documentation text for the release. Plain text only: no trading code in this file."""

README = r"""# KHANBABA AI Trading Desk

{{SCREENSHOT}}A local market-analysis dashboard for **MetaTrader 5** on Windows. It reads prices from your own **demo account**, runs a rule-based multi-timeframe analysis, shows the result in your browser and keeps a trade journal. **It never places trades.**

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
"""

ARCHITECTURE = r"""# Architecture

The Desk is a local Flask server plus a browser page. MetaTrader 5 is read through the official Python package; nothing is ever sent to MetaTrader.

## Data flow

## Folders and files

| Path | What it is |
|---|---|
| `server.py` | Flask server: pages, JSON APIs, background threads (radar, trend feed, news feeds, alerts) |
| `app/core/mt5_data.py` | Candles, prices, watchlist file, demo-only guard |
| `app/core/dailyfix.py` | Merges the broker's short Sunday daily bar into Monday |
| `app/core/journal.py` | SQLite trade journal (records and statistics only) |
| `app/core/alertsdb.py` | Price alerts |
| `app/core/trenddb.py`, `trendfeed.py` | Paper forward test of a daily breakout rule |
| `app/core/newsfeed.py` | Reads RSS, ICS and JSON feeds, caches them, builds the Fundamentals data |
| `app/core/telegram_*.py`, `botdb.py` | Experimental Telegram alert bot (alerts and journal logging only) |
| `app/analysis/indicators.py` | EMA, RSI, ATR, session VWAP |
| `app/analysis/structure.py` | Swing points, bias, breaks of structure |
| `app/analysis/levels.py` | Previous day/week/month levels, equal highs/lows, fair value gaps, "is this candle complete" logic |
| `app/analysis/zones.py` | FVG, order-block candidates and liquidity for the chart overlay |
| `app/analysis/sessions.py` | Session windows and the forex week (daylight-saving aware) |
| `app/analysis/markethours.py` | Open/closed per market category |
| `app/analysis/risk.py` | Position size from the broker's contract specifications |
| `app/analysis/analyze.py` | The orchestrator |
| `app/analysis/state.py` | The single decision state (READY, NEAR, WATCH, NO TRADE, DATA ERROR) |
| `app/analysis/radar.py` | Turns an analysis into a tier and schedules background checks |
| `app/analysis/newsrisk.py` | The news gate |
| `app/analysis/trend.py` | The breakout rules |
| `web/desk.html`, `desk*.css/js` | The Desk (home page) |
| `web/index.html` and the other `web/*.js` | The classic page at `/classic` |
| `config/*.json` | Watchlist, settings, sessions, market hours, feed sources, fundamentals profiles, radar timing |
| `tests/` | pytest suite (no MetaTrader terminal needed) |
| `run_*.py`, `check_*.py` | Command-line tools: analysis, scanner, backtests, strategy lab, feed and data checks |

Runtime data (`data/`: journal, alerts, caches, screenshots) is created on first use and is not part of the repository.

## One analysis

1. Ticks and candles for W1, D1, H4, H1, M15, M5. The last candle is dropped only while it is still forming (on a closed market it is already complete).
2. Structure (swing highs and lows) per timeframe; direction exists only when D1 and H4 agree.
3. Previous day/week/month levels, equal highs/lows, unfilled fair value gaps.
4. Entry zone (a fair value gap in the trade direction), stop beyond the last M15 swing, targets from real levels first.
5. Score out of 100 from weighted checks (`config/settings.json`). The score is a checklist result, not a probability.
6. Blockers: market closed, stale data, no real target, risk-to-reward under 1.5, a high-impact news event for the market's currencies.
7. Decision and state. READY needs a SETUP decision (score 70 or more and confirmation). A plan is shown only when the decision is not NO TRADE.
8. Position size from the broker's tick value and contract size; it refuses to round up past the risk budget.

## Background threads (in `server.py`)

- **Radar**: re-analyses watchlist markets (near ones more often).
- **Trend feed**: updates the paper breakout log every 15 minutes.
- **News**: refreshes feeds when due.
- **Alerts**: checks live prices every few seconds.

## Persistence

SQLite files in `data/` (journal, alerts, trend log, bot log) and JSON caches. All writes go through small modules with their own tests.

## Front end

Plain JavaScript, no build step. `desk_core.js` holds the data layer and events, `desk_ui.js` the main panels, `desk_chart.js` the chart (Lightweight Charts from a CDN), `desk_zones.js` the zone overlay, `desk_tabs.js` the journal, alerts and trend tabs, `desk_assist.js` the rule-based assistant. A test checks that every element the scripts look up exists.
"""

USER_GUIDE = r"""# User guide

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
"""

SECURITY = r"""# Security

## What the program will not do

- It never places, modifies or closes trades. No file contains order-sending code, and `tests/test_safety.py` fails if one ever does.
- It refuses to connect to a non-demo MT5 account.
- It never asks for, reads or stores your MT5 password. You log in inside MT5.
- It never moves money.

## What you must do

- The server listens on `127.0.0.1` only and has **no login**. Never expose port 8000 to a network or the internet.
- Actions that change files (add/remove a symbol, journal entries, alerts) require a custom header, so another website cannot trigger them from your browser.
- Feeds are fetched over https only, with certificate checking on. Feed XML that declares entities is rejected.

## Secrets

- The only secret the project can hold is a Telegram bot token in `config/telegram.json` (optional, experimental). It is excluded from git and from the release zip.
- **Never paste a token or password into a chat, an issue or a commit.** If you ever do, revoke it (for a Telegram bot: send `/revoke` to @BotFather) and create a new one.
- Before every push, check that nothing sensitive is tracked: `git ls-files` should show no `telegram.json`, `.db`, `.csv` or `.env` files.

## Reporting a problem

Open an issue without secrets or account details, or contact the maintainer privately for anything sensitive.
"""

CONTRIBUTING = r"""# Contributing and updating

You are welcome to rewrite, extend or fix any part of this project.

## One rule

This is a **read-only analysis tool**. A change that adds order-sending code or automatic trading will fail `tests/test_safety.py`, and the project does not accept it.

## Set up (Windows)

Open MetaTrader 5 on a demo account, then `python server.py` and visit `http://127.0.0.1:8000`.

## Making a change

Then open a pull request on GitHub (or, on your own fork, merge it yourself). Run the tests before every commit.

## Getting new versions

## Common changes

- **Another symbol**: pick it from the symbol list and press "+ Add to watchlist", or edit `config/watchlist.json`.
- **Another time zone or session hours**: `config/sessions.json`.
- **Market hours** of a category: `config/market_hours.json`. Times are local to the reference city, so daylight saving follows it.
- **Another news feed**: add an entry to `config/sources.json` (`kind` is `rss`, `ics` or `json_calendar`; https only; set `currencies` and `trust`). Check `python check_feeds.py`.
- **What drives a market** in the Fundamentals tab: `config/fundamentals.json`.
- **Score weights or risk**: `config/settings.json`.
- **A new analysis rule**: put the calculation in `app/analysis/` as a pure function, call it from `analyze.py`, add tests under `tests/`.
- **A new strategy idea**: write the rules and the pass criteria down first, then test it with `run_strategies.py` or `run_trend.py` style scripts on several periods, with and without doubled costs. Do not tune parameters on the data you judge them on.

## Style

Small functions, plain names, comments only where the reason is not obvious. No new dependencies unless there is a strong reason. The front end is plain JavaScript with no build step.
"""

TROUBLESHOOTING = r"""# Troubleshooting

| Problem | What to do |
|---|---|
| `python is not recognized` | Install 64-bit Python from python.org with "Add python.exe to PATH", then reopen the window. |
| `MT5 failed to start` | Open MetaTrader 5 and log in to a demo account first. |
| `not logged in` | MT5 is open but has no account. Log in. |
| `Account is not DEMO` | By design. Switch MT5 to a demo account. |
| Several MT5 terminals | Put the path of the one you want in `config/terminal.json`: `{"path": "C:\\Program Files\\MetaTrader 5\\terminal64.exe"}`. |
| "no price" for a symbol | That name does not exist at your broker. Choose from the symbol list. |
| Everything says `closed` | Forex and metals are closed at weekends and during daily breaks. Crypto trades 24/7. |
| Page does not update after a change | Press Ctrl+F5. |
| Chart is empty | No internet, or an ad-blocker blocks `unpkg.com`. |
| Port 8000 already in use | Close the other copy of the server. |
| Very slow the first time | MT5 is downloading history for a symbol. Wait; later runs are fast. |
| `No module named app` | Run commands from the project folder with the environment active. |
| PowerShell "scripts are disabled" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer Y. |
| A feed fails with a certificate error | `pip install truststore` (already in `requirements.txt`). |
| A feed returns HTTP 403 | The site refuses automated requests. Switch that source off in `config/sources.json`; do not work around it. |
| Telegram does not connect | Some networks block `api.telegram.org`. Run `python check_telegram.py` and `python check_tls.py`. |
| Prices look stale on a weekend | Expected: the market is closed. The Data chip says so. |

Useful checks: `python check_env.py` (environment report), `python check_feeds.py` (reads every feed), `python check_data.py BTCUSD XAUUSD` (candle and level audit), `python verify_trend.py` (the trend log engine against the backtest).
"""

STATUS = r"""# Development status

Last updated {{DATE}}. Python 3.14, Windows 11, Exness demo account (MT5).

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
"""

INSTALL_BAT = r"""@echo off
cd /d "%~dp0"
echo === KHANBABA AI Trading Desk: install ===
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install 64-bit Python from python.org and tick Add python.exe to PATH, then run this again.
  pause
  exit /b 1
)
python -c "import struct,sys; sys.exit(0 if struct.calcsize('P')*8==64 else 1)"
if errorlevel 1 (
  echo This needs 64-bit Python. Install the 64-bit version from python.org.
  pause
  exit /b 1
)
if not exist venv python -m venv venv
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Install failed. Check your internet connection and read docs\TROUBLESHOOTING.md
  pause
  exit /b 1
)
echo.
echo Running self-tests...
python -m pytest -q
echo.
echo Install finished. Next: open MetaTrader 5, log in to a DEMO account, then double-click START_TRADING_DESK.bat
pause
"""

START_BAT = r"""@echo off
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
  echo Run INSTALL.bat first.
  pause
  exit /b 1
)
call venv\Scripts\activate.bat
echo Starting KHANBABA AI Trading Desk. Keep this window open.
echo MetaTrader 5 must be open and logged in to a DEMO account.
if exist config\telegram.json start "KHANBABA SIGNAL BOT" cmd /k "call venv\Scripts\activate.bat && python run_bot.py"
start "" http://127.0.0.1:8000
python server.py
pause
"""

GITIGNORE = """venv/
__pycache__/
*.pyc
.pytest_cache/
data/
logs/
dist/
web_backup*/
*.bak
*.bak_*
.env
*.db
*.csv
config/telegram.json
"""

GITATTRIBUTES = """* text=auto
*.py text eol=lf
*.js text eol=lf
*.css text eol=lf
*.html text eol=lf
*.json text eol=lf
*.md text eol=lf
*.bat text eol=crlf
"""

DOCS = {
    "README.md": README,
    "docs/ARCHITECTURE.md": ARCHITECTURE,
    "docs/USER_GUIDE.md": USER_GUIDE,
    "docs/SECURITY.md": SECURITY,
    "docs/CONTRIBUTING.md": CONTRIBUTING,
    "docs/TROUBLESHOOTING.md": TROUBLESHOOTING,
    "docs/DEVELOPMENT_STATUS.md": STATUS,
}


def mit(name, year):
    return """MIT License

Copyright (c) %s %s

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
""" % (year, name)


# END OF FILE
