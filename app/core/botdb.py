"""Signal log for the Telegram bot (SQLite) plus a heartbeat file the dashboard reads."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "bot.db"
STATUS = ROOT / "data" / "bot_status.json"

SCHEMA = """CREATE TABLE IF NOT EXISTS signals (
 id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, symbol TEXT NOT NULL,
 direction TEXT NOT NULL, grade TEXT, score REAL, entry REAL, stop REAL, tp1 REAL, tp2 REAL, tp3 REAL,
 lots REAL, risk_pct REAL, session TEXT, setup TEXT, status TEXT NOT NULL DEFAULT 'sent', trade_id INTEGER)"""
COLS = ("symbol", "direction", "grade", "score", "entry", "stop", "tp1", "tp2", "tp3", "lots", "risk_pct", "session", "setup")


def _conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute(SCHEMA)
    return c


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds")


def _run(sql, args=(), fetch=None):
    with closing(_conn()) as c:
        cur = c.execute(sql, args)
        c.commit()
        if fetch == "all":
            return [dict(r) for r in cur.fetchall()]
        if fetch == "one":
            r = cur.fetchone()
            return dict(r) if r else None
        return cur.lastrowid if sql.lstrip().upper().startswith("INSERT") else cur.rowcount


def add_signal(d):
    return _run("INSERT INTO signals (created_at, " + ", ".join(COLS) + ") VALUES (" + ",".join("?" * (len(COLS) + 1)) + ")",
                (_iso(datetime.now(timezone.utc)),) + tuple(d.get(k) for k in COLS))


def get(sid):
    return _run("SELECT * FROM signals WHERE id=?", (sid,), "one")


def set_status(sid, status, trade_id=None):
    _run("UPDATE signals SET status=?, trade_id=COALESCE(?, trade_id) WHERE id=?", (status, trade_id, sid))


def recent(n=10):
    rows = _run("SELECT id, created_at, symbol, direction, grade, score, status FROM signals ORDER BY id DESC LIMIT ?", (n,), "all")
    for r in rows:
        r["time"] = r.pop("created_at")
    return rows


def count_today():
    start = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    r = _run("SELECT COUNT(*) AS n FROM signals WHERE created_at >= ? AND status != 'failed'", (_iso(start),), "one")
    return r["n"]


def recently_sent(symbol, direction, hours):
    since = _iso(datetime.now(timezone.utc) - timedelta(hours=hours))
    r = _run("SELECT COUNT(*) AS n FROM signals WHERE symbol=? AND direction=? AND created_at >= ? AND status != 'failed'",
             (symbol, direction, since), "one")
    return r["n"] > 0


def expire_old(minutes):
    cutoff = _iso(datetime.now(timezone.utc) - timedelta(minutes=minutes))
    return _run("UPDATE signals SET status='expired' WHERE status='sent' AND created_at < ?", (cutoff,))


def age_minutes(sig):
    return (datetime.now(timezone.utc) - datetime.fromisoformat(sig["created_at"])).total_seconds() / 60


def write_status(d):
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    d = dict(d)
    d["time"] = _iso(datetime.now(timezone.utc))
    tmp = STATUS.with_suffix(".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.replace(str(tmp), str(STATUS))


def read_status():
    try:
        return json.loads(STATUS.read_text(encoding="utf-8"))
    except Exception:
        return None
