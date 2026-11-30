# Architecture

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
