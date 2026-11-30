# Security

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
