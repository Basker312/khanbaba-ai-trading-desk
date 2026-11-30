"""Price alerts (SQLite). A notice only: there are no trading functions here."""
import math
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "alerts.db"
SYMBOL_RE = re.compile(r"^[A-Z0-9._#-]{2,24}$")
MAX_ACTIVE = 30

SCHEMA = """CREATE TABLE IF NOT EXISTS alerts (
 id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, op TEXT NOT NULL, price REAL NOT NULL,
 note TEXT, created_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
 triggered_at TEXT, trigger_price REAL, notified INTEGER NOT NULL DEFAULT 0)"""


def _conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute(SCHEMA)
    return c


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def evaluate(op, price, bid):
    return bid >= price if op == "above" else bid <= price


def add_alert(symbol, price, note, bid):
    """Returns (id, op). op is chosen from which side of the current price the level is on."""
    symbol = str(symbol or "").upper().strip()
    if not SYMBOL_RE.match(symbol):
        raise ValueError("Invalid symbol")
    try:
        price = float(price)
    except (TypeError, ValueError):
        raise ValueError("The price must be a number")
    if not math.isfinite(price) or price <= 0:
        raise ValueError("The price must be a positive number")
    if bid is None or not math.isfinite(float(bid)):
        raise ValueError("No current price to compare with yet")
    bid = float(bid)
    if price == bid:
        raise ValueError("That is the current price. Pick a level above or below it.")
    op = "above" if price > bid else "below"
    with closing(_conn()) as c:
        n = c.execute("SELECT COUNT(*) FROM alerts WHERE status='active'").fetchone()[0]
        if n >= MAX_ACTIVE:
            raise ValueError("You already have %d active alerts. Cancel one first." % MAX_ACTIVE)
        cur = c.execute("INSERT INTO alerts (symbol, op, price, note, created_at) VALUES (?,?,?,?,?)",
                        (symbol, op, price, str(note or "").strip()[:120], _now()))
        c.commit()
        return cur.lastrowid, op


def active():
    with closing(_conn()) as c:
        return [dict(r) for r in c.execute("SELECT * FROM alerts WHERE status='active' ORDER BY id")]


def list_alerts(limit=60):
    with closing(_conn()) as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM alerts ORDER BY CASE status WHEN 'active' THEN 0 ELSE 1 END, id DESC LIMIT ?", (limit,))]


def cancel(alert_id):
    with closing(_conn()) as c:
        cur = c.execute("UPDATE alerts SET status='cancelled' WHERE id=? AND status='active'", (int(alert_id),))
        c.commit()
        return cur.rowcount > 0


def check(bids):
    """bids: {symbol: current bid}. Marks alerts whose level was reached and returns them."""
    fired = []
    with closing(_conn()) as c:
        for a in [dict(r) for r in c.execute("SELECT * FROM alerts WHERE status='active'")]:
            bid = bids.get(a["symbol"])
            if bid is not None and evaluate(a["op"], a["price"], bid):
                c.execute("UPDATE alerts SET status='triggered', triggered_at=?, trigger_price=? WHERE id=? AND status='active'",
                          (_now(), float(bid), a["id"]))
                a["trigger_price"] = float(bid)
                fired.append(a)
        c.commit()
    return fired
