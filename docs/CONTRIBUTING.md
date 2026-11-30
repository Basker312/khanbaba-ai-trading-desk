# Contributing and updating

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
