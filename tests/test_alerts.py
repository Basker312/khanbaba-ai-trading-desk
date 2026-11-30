import pytest

from app.core import alertsdb


@pytest.fixture(autouse=True)
def tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(alertsdb, "DB", tmp_path / "a.db")


def test_direction_follows_the_side_of_the_current_price():
    _, up = alertsdb.add_alert("XAUUSD", 3700, "", 3650)
    _, down = alertsdb.add_alert("XAUUSD", 3600, "", 3650)
    assert up == "above" and down == "below"


def test_bad_input_is_rejected():
    for args in (("XAUUSD", 3650, "", 3650), ("XAUUSD", "abc", "", 3650), ("XAUUSD", -5, "", 3650),
                 ("XAUUSD", float("nan"), "", 3650), ("bad symbol!", 3700, "", 3650), ("XAUUSD", 3700, "", None)):
        with pytest.raises(ValueError):
            alertsdb.add_alert(*args)


def test_evaluate():
    assert alertsdb.evaluate("above", 100, 100) and alertsdb.evaluate("above", 100, 101)
    assert not alertsdb.evaluate("above", 100, 99.9)
    assert alertsdb.evaluate("below", 100, 100) and alertsdb.evaluate("below", 100, 99)
    assert not alertsdb.evaluate("below", 100, 100.1)


def test_alert_fires_once_and_only_for_its_symbol():
    alertsdb.add_alert("XAUUSD", 3700, "n", 3650)
    alertsdb.add_alert("EURUSD", 1.2, "", 1.1)
    assert alertsdb.check({"XAUUSD": 3690}) == []
    fired = alertsdb.check({"XAUUSD": 3701})
    assert len(fired) == 1 and fired[0]["symbol"] == "XAUUSD" and fired[0]["trigger_price"] == 3701
    assert alertsdb.check({"XAUUSD": 3800}) == []
    assert [a["symbol"] for a in alertsdb.active()] == ["EURUSD"]


def test_cancelled_alerts_do_not_fire():
    aid, _ = alertsdb.add_alert("XAUUSD", 3700, "", 3650)
    assert alertsdb.cancel(aid) is True and alertsdb.cancel(aid) is False
    assert alertsdb.check({"XAUUSD": 9999}) == []


def test_limit_on_active_alerts(monkeypatch):
    monkeypatch.setattr(alertsdb, "MAX_ACTIVE", 2)
    alertsdb.add_alert("XAUUSD", 3700, "", 3650)
    alertsdb.add_alert("XAUUSD", 3710, "", 3650)
    with pytest.raises(ValueError):
        alertsdb.add_alert("XAUUSD", 3720, "", 3650)


def test_note_is_trimmed():
    alertsdb.add_alert("XAUUSD", 3700, "x" * 500, 3650)
    assert len(alertsdb.list_alerts()[0]["note"]) == 120
