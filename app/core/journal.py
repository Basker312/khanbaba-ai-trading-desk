"""Trade journal (SQLite). Records and statistics only. No trading functions."""
import math
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "journal.db"
SHOTS = ROOT / "data" / "screenshots"
SOURCES = ("demo_manual", "paper", "simulated")
SESSIONS = ("Asian", "London", "New York", "Overlap", "Other")

SCHEMA = """CREATE TABLE IF NOT EXISTS trades (
 id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, symbol TEXT NOT NULL,
 direction TEXT NOT NULL, entry REAL NOT NULL, stop REAL NOT NULL, tp1 REAL, tp2 REAL, tp3 REAL,
 risk_pct REAL, lots REAL, source TEXT NOT NULL, setup TEXT, session TEXT, notes TEXT,
 status TEXT NOT NULL DEFAULT 'open', exit_price REAL, result_r REAL, closed_at TEXT,
 mistakes TEXT, emotion TEXT, screenshot TEXT)"""


def _conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB))
    c.row_factory = sqlite3.Row
    c.execute(SCHEMA)
    return c


def _num(v, name, required=True, lo=None, hi=None):
    if v is None or v == "":
        if required:
            raise ValueError(f"{name} is required")
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(x):
        raise ValueError(f"{name} must be a real number")
    if lo is not None and x < lo:
        raise ValueError(f"{name} must be at least {lo}")
    if hi is not None and x > hi:
        raise ValueError(f"{name} must be at most {hi}")
    return x


def _txt(v, n):
    return str(v or "").strip()[:n]


def calc_r(direction, entry, stop, exit_price):
    risk = abs(entry - stop)
    if risk <= 0:
        raise ValueError("stop equals entry")
    move = exit_price - entry if direction == "BUY" else entry - exit_price
    return move / risk


def add_trade(d):
    symbol = _txt(d.get("symbol"), 24).upper()
    if not re.match(r"^[A-Z0-9._#-]{2,24}$", symbol):
        raise ValueError("Invalid symbol")
    direction = _txt(d.get("direction"), 4).upper()
    if direction not in ("BUY", "SELL"):
        raise ValueError("Direction must be BUY or SELL")
    entry = _num(d.get("entry"), "Entry", lo=0.0000001)
    stop = _num(d.get("stop"), "Stop", lo=0.0000001)
    if direction == "BUY" and stop >= entry:
        raise ValueError("For a BUY the stop must be below the entry")
    if direction == "SELL" and stop <= entry:
        raise ValueError("For a SELL the stop must be above the entry")
    tps = [_num(d.get(k), k.upper(), required=False, lo=0) for k in ("tp1", "tp2", "tp3")]
    risk_pct = _num(d.get("risk_pct"), "Risk %", required=False, lo=0, hi=5)
    lots = _num(d.get("lots"), "Lots", required=False, lo=0)
    source = _txt(d.get("source"), 20)
    if source not in SOURCES:
        raise ValueError("Source must be one of: " + ", ".join(SOURCES))
    session = _txt(d.get("session"), 20)
    session = session if session in SESSIONS else "Other"
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO trades (created_at, symbol, direction, entry, stop, tp1, tp2, tp3, risk_pct, lots,"
            " source, setup, session, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), symbol, direction, entry, stop,
             tps[0], tps[1], tps[2], risk_pct, lots, source, _txt(d.get("setup"), 200), session,
             _txt(d.get("notes"), 1000)))
        return cur.lastrowid


def close_trade(tid, exit_price, notes="", mistakes="", emotion=""):
    exit_price = _num(exit_price, "Exit price", lo=0.0000001)
    with _conn() as c:
        row = c.execute("SELECT * FROM trades WHERE id=?", (tid,)).fetchone()
        if row is None:
            raise ValueError("Trade not found")
        if row["status"] != "open":
            raise ValueError("Trade is already closed")
        r = calc_r(row["direction"], row["entry"], row["stop"], exit_price)
        old = row["notes"] or ""
        new_notes = (old + " | " if old and notes else old) + _txt(notes, 1000)
        c.execute("UPDATE trades SET status='closed', exit_price=?, result_r=?, closed_at=?, notes=?,"
                  " mistakes=?, emotion=? WHERE id=?",
                  (exit_price, r, datetime.now(timezone.utc).isoformat(timespec="seconds"), new_notes[:2000],
                   _txt(mistakes, 500), _txt(emotion, 200), tid))
        return r


def delete_trade(tid):
    with _conn() as c:
        c.execute("DELETE FROM trades WHERE id=?", (tid,))
    for ext in ("png", "jpg"):
        p = SHOTS / f"{tid}.{ext}"
        if p.exists():
            p.unlink()


def trade_exists(tid):
    with _conn() as c:
        return c.execute("SELECT 1 FROM trades WHERE id=?", (tid,)).fetchone() is not None


def set_screenshot(tid, filename):
    with _conn() as c:
        c.execute("UPDATE trades SET screenshot=? WHERE id=?", (filename, tid))


def list_trades(limit=500):
    with _conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM trades ORDER BY id DESC LIMIT ?", (limit,))]


def _agg(rs):
    n = len(rs)
    if n == 0:
        return None
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r < 0]
    gl = abs(sum(losses))
    return {"n": n, "win_rate": len(wins) / n * 100, "avg_r": sum(rs) / n, "total_r": sum(rs),
            "profit_factor": (sum(wins) / gl) if gl > 0 else None,
            "avg_win": (sum(wins) / len(wins)) if wins else None,
            "avg_loss": (sum(losses) / len(losses)) if losses else None}


def stats():
    with _conn() as c:
        closed = [dict(r) for r in c.execute(
            "SELECT * FROM trades WHERE status='closed' ORDER BY closed_at, id")]
        open_n = c.execute("SELECT COUNT(*) FROM trades WHERE status='open'").fetchone()[0]
    rs = [t["result_r"] for t in closed]
    overall = _agg(rs)
    if overall:
        eq = peak = dd = 0.0
        for r in rs:
            eq += r
            peak = max(peak, eq)
            dd = max(dd, peak - eq)
        overall["max_drawdown_r"] = dd
    out = {"overall": overall, "open": open_n}
    for key in ("symbol", "session", "source"):
        groups = {}
        for t in closed:
            groups.setdefault(t[key] or "-", []).append(t["result_r"])
        out["by_" + key] = {k: _agg(v) for k, v in sorted(groups.items())}
    return out
