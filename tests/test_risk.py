from types import SimpleNamespace

from app.analysis import risk


def fake_forex():
    # EURUSD-like: 1 pip (0.0001) = $10 per lot, so $100,000 per 1.0 price unit per lot.
    return SimpleNamespace(trade_tick_size=0.00001, trade_tick_value=1.0,
                           trade_tick_value_loss=1.0, trade_tick_value_profit=1.0,
                           volume_step=0.01, volume_min=0.01, volume_max=100.0)


def fake_gold():
    # Gold-like: contract 100 oz, so $100 per 1.00 price move per lot.
    return SimpleNamespace(trade_tick_size=0.01, trade_tick_value=1.0,
                           trade_tick_value_loss=1.0, trade_tick_value_profit=1.0,
                           volume_step=0.01, volume_min=0.01, volume_max=100.0)


def test_forex_position_size(monkeypatch):
    monkeypatch.setattr(risk.mt5, "symbol_info", lambda s: fake_forex())
    # 50 pip stop = $500 per lot. Risk 1% of 10,000 = $100 -> 0.2 lots.
    r = risk.position_size("EURUSD", 1.1000, 1.0950, 10000, 1.0)
    assert r["ok"] is True
    assert abs(r["lots"] - 0.2) < 1e-9
    assert abs(r["risk_amount"] - 100.0) < 1e-9


def test_gold_position_size(monkeypatch):
    monkeypatch.setattr(risk.mt5, "symbol_info", lambda s: fake_gold())
    # $10 stop = $1000 per lot. Risk 1% of 10,000 = $100 -> 0.1 lots.
    r = risk.position_size("XAUUSD", 2000.0, 1990.0, 10000, 1.0)
    assert abs(r["lots"] - 0.1) < 1e-9


def test_short_side_uses_distance_not_direction(monkeypatch):
    monkeypatch.setattr(risk.mt5, "symbol_info", lambda s: fake_forex())
    buy = risk.position_size("EURUSD", 1.1000, 1.0950, 10000, 1.0)
    sell = risk.position_size("EURUSD", 1.1000, 1.1050, 10000, 1.0)
    assert abs(buy["lots"] - sell["lots"]) < 1e-9


def test_refuses_to_size_up_when_budget_too_small(monkeypatch):
    monkeypatch.setattr(risk.mt5, "symbol_info", lambda s: fake_forex())
    r = risk.position_size("EURUSD", 1.1000, 1.0950, 100, 0.5)  # $0.50 budget
    assert r["ok"] is False
    assert abs(r["risk_at_min_lot"] - 5.0) < 1e-9


def test_zero_stop_distance_returns_none(monkeypatch):
    monkeypatch.setattr(risk.mt5, "symbol_info", lambda s: fake_forex())
    assert risk.position_size("EURUSD", 1.1, 1.1, 10000, 1.0) is None


def test_value_of_move(monkeypatch):
    monkeypatch.setattr(risk.mt5, "symbol_info", lambda s: fake_forex())
    # 50 pips on 0.2 lots = $100.
    assert abs(risk.value_of_move("EURUSD", 0.0050, 0.2) - 100.0) < 1e-6
