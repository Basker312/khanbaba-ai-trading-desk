"""Forward-test log for the trend rules (SQLite). Records only: no trading functions."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "trend.db"
STATUS = ROOT / "data" / "trend_status.json"

TRADES_SQL = """CREATE TABLE IF NOT EXISTS trend_trades (
 id INTEGER PRIMARY KEY AUTOINCREMENT, symbol TEXT NOT NULL, side TEXT NOT NULL,
 signal_time TEXT NOT NULL, entry_time TEXT, entry REAL, stop REAL, atr REAL, risk REAL,
 status TEXT NOT NULL, exit_time TEXT, exit_price REAL, reason TEXT, mark REAL,
 gross_r REAL, cost_r REAL, net_r REAL, first_seen TEXT NOT NULL, notified INTEGER NOT NULL DEFAULT 0,
 UNIQUE(symbol, signal_time))"""
META_SQL = "CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)"


def _conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB), timeout=10)
    c.row_factory = sqlite3.Row
    c.execute(TRADES_SQL)
    c.execute(META_SQL)
    return c


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ts(x):
    return None if x is None else pd.Timestamp(x).strftime("%Y-%m-%dT%H:%M:%S")


def get_start(create=True):
    with closing(_conn()) as c:
        r = c.execute("SELECT v FROM meta WHERE k='start_date'").fetchone()
        if r:
            return r["v"]
        if not create:
            return None
        d = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        c.execute("INSERT INTO meta (k, v) VALUES ('start_date', ?)", (d,))
        c.commit()
        return d


def upsert(t):
    """Insert or update one trade. Returns True when it is new."""
    net = float(t["gross_R"]) - float(t["cost_R"])
    args = (t["symbol"], t["side"], _ts(t["signal_time"]), _ts(t["entry_time"]), t["entry"], t["stop"], t["atr"], t["risk"],
            t["status"], _ts(t.get("exit_time")), t.get("exit"), t["reason"], t.get("mark"),
            float(t["gross_R"]), float(t["cost_R"]), net)
    with closing(_conn()) as c:
        existed = c.execute("SELECT 1 FROM trend_trades WHERE symbol=? AND signal_time=?", (t["symbol"], _ts(t["signal_time"]))).fetchone()
        c.execute("""INSERT INTO trend_trades (symbol, side, signal_time, entry_time, entry, stop, atr, risk, status,
                     exit_time, exit_price, reason, mark, gross_r, cost_r, net_r, first_seen)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                     ON CONFLICT(symbol, signal_time) DO UPDATE SET entry_time=excluded.entry_time, entry=excluded.entry,
                     stop=excluded.stop, atr=excluded.atr, risk=excluded.risk, status=excluded.status,
                     exit_time=excluded.exit_time, exit_price=excluded.exit_price, reason=excluded.reason,
                     mark=excluded.mark, gross_r=excluded.gross_r, cost_r=excluded.cost_r, net_r=excluded.net_r""",
                  args + (_now(),))
        c.commit()
    return existed is None


def list_trades(limit=200):
    with closing(_conn()) as c:
        return [dict(r) for r in c.execute("SELECT * FROM trend_trades ORDER BY signal_time DESC, id DESC LIMIT ?", (limit,))]


def _agg(rs):
    a = np.asarray(rs, dtype=float)
    n = len(a)
    if n == 0:
        return None
    w, l = a[a > 0].sum(), -a[a < 0].sum()
    eq = np.cumsum(a)
    dd = float((np.maximum.accumulate(np.concatenate(([0.0], eq)))[1:] - eq).max())
    return {"n": n, "win_rate": float((a > 0).mean() * 100), "avg_r": float(a.mean()), "total_r": float(a.sum()),
            "profit_factor": float(w / l) if l > 0 else None, "max_drawdown_r": dd}


def stats():
    with closing(_conn()) as c:
        closed = [dict(r) for r in c.execute("SELECT * FROM trend_trades WHERE status='closed' ORDER BY exit_time, id")]
        opened = [dict(r) for r in c.execute("SELECT * FROM trend_trades WHERE status='open'")]
    by = {}
    for t in closed:
        by.setdefault(t["symbol"], []).append(t["net_r"])
    return {"overall": _agg([t["net_r"] for t in closed]), "open": len(opened),
            "open_r": float(sum(t["net_r"] for t in opened)), "by_symbol": {k: _agg(v) for k, v in sorted(by.items())}}


def write_status(d):
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    d = dict(d)
    d["time"] = _now()
    tmp = STATUS.with_suffix(".tmp")
    tmp.write_text(json.dumps(d), encoding="utf-8")
    os.replace(str(tmp), str(STATUS))


def read_status():
    try:
        return json.loads(STATUS.read_text(encoding="utf-8"))
    except Exception:
        return None
