# Troubleshooting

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
