import pytest

from app.core import botdb


@pytest.fixture(autouse=True)
def tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(botdb, "DB", tmp_path / "b.db")
    monkeypatch.setattr(botdb, "STATUS", tmp_path / "s.json")


def sig(**k):
    d = {"symbol": "XAUUSD", "direction": "SELL", "grade": "B", "score": 74, "entry": 3572, "stop": 3580,
         "tp1": 3560, "tp2": None, "tp3": None, "lots": 0.05, "risk_pct": 0.5, "session": "London", "setup": "t"}
    d.update(k)
    return d


def test_cooldown_applies_to_same_symbol_and_direction_only():
    botdb.add_signal(sig())
    assert botdb.recently_sent("XAUUSD", "SELL", 4) is True
    assert botdb.recently_sent("XAUUSD", "BUY", 4) is False
    assert botdb.recently_sent("EURUSD", "SELL", 4) is False


def test_failed_signals_do_not_count():
    sid = botdb.add_signal(sig())
    botdb.set_status(sid, "failed")
    assert botdb.recently_sent("XAUUSD", "SELL", 4) is False
    assert botdb.count_today() == 0


def test_daily_count():
    botdb.add_signal(sig())
    botdb.add_signal(sig(symbol="EURUSD"))
    assert botdb.count_today() == 2


def test_old_signals_expire():
    sid = botdb.add_signal(sig())
    botdb._run("UPDATE signals SET created_at=? WHERE id=?", ("2020-01-01T00:00:00+00:00", sid))
    botdb.expire_old(15)
    assert botdb.get(sid)["status"] == "expired"
