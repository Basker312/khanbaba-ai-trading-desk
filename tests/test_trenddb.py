import pandas as pd
import pytest

from app.core import trenddb


@pytest.fixture(autouse=True)
def tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(trenddb, "DB", tmp_path / "t.db")
    monkeypatch.setattr(trenddb, "STATUS", tmp_path / "s.json")


def trade(**k):
    t = {"symbol": "XAUUSD", "side": "BUY", "signal_time": pd.Timestamp("2026-12-01"),
         "entry_time": pd.Timestamp("2026-12-02"), "entry": 100.0, "stop": 95.0, "atr": 2.5, "risk": 5.0,
         "status": "open", "exit_time": None, "exit": None, "mark": 103.0, "reason": "open at end",
         "gross_R": 0.6, "cost_R": 0.1}
    t.update(k)
    return t


def test_upsert_is_idempotent_and_updates():
    assert trenddb.upsert(trade()) is True
    closed = trade(status="closed", exit=110.0, exit_time=pd.Timestamp("2026-12-10"), reason="channel", gross_R=2.0)
    assert trenddb.upsert(closed) is False
    rows = trenddb.list_trades()
    assert len(rows) == 1 and rows[0]["status"] == "closed" and abs(rows[0]["net_r"] - 1.9) < 1e-9


def test_stats_use_closed_trades_only():
    trenddb.upsert(trade(signal_time=pd.Timestamp("2026-12-01"), status="closed", exit=110.0,
                         exit_time=pd.Timestamp("2026-12-10"), reason="channel", gross_R=2.1, cost_R=0.1))
    trenddb.upsert(trade(signal_time=pd.Timestamp("2026-12-03"), status="closed", exit=95.0,
                         exit_time=pd.Timestamp("2026-12-05"), reason="stop", gross_R=-0.9, cost_R=0.1))
    trenddb.upsert(trade(signal_time=pd.Timestamp("2026-12-20")))
    s = trenddb.stats()
    o = s["overall"]
    assert s["open"] == 1
    assert o["n"] == 2 and abs(o["avg_r"] - 0.5) < 1e-9 and abs(o["profit_factor"] - 2.0) < 1e-9


def test_start_date_is_set_once():
    assert trenddb.get_start(create=False) is None
    d = trenddb.get_start()
    assert trenddb.get_start() == d and trenddb.get_start(create=False) == d
