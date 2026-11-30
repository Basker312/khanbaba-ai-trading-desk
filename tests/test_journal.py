import pytest

from app.core import journal as jr


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(jr, "DB", tmp_path / "j.db")
    monkeypatch.setattr(jr, "SHOTS", tmp_path / "shots")


def base(**kw):
    d = {"symbol": "eurusd", "direction": "SELL", "entry": 100, "stop": 101, "source": "paper"}
    d.update(kw)
    return d


def test_sell_to_target_is_positive_r():
    tid = jr.add_trade(base())
    assert abs(jr.close_trade(tid, 98) - 2.0) < 1e-9


def test_buy_stopped_out_is_minus_one():
    tid = jr.add_trade(base(direction="BUY", entry=100, stop=99))
    assert abs(jr.close_trade(tid, 99) + 1.0) < 1e-9


def test_stop_on_wrong_side_is_rejected():
    with pytest.raises(ValueError):
        jr.add_trade(base(direction="SELL", entry=100, stop=99))
    with pytest.raises(ValueError):
        jr.add_trade(base(direction="BUY", entry=100, stop=101))


def test_bad_source_symbol_and_numbers_are_rejected():
    with pytest.raises(ValueError):
        jr.add_trade(base(source="live"))
    with pytest.raises(ValueError):
        jr.add_trade(base(symbol="bad symbol!"))
    with pytest.raises(ValueError):
        jr.add_trade(base(entry="abc"))
    with pytest.raises(ValueError):
        jr.add_trade(base(risk_pct=50))


def test_cannot_close_twice():
    tid = jr.add_trade(base())
    jr.close_trade(tid, 99)
    with pytest.raises(ValueError):
        jr.close_trade(tid, 99)


def test_stats_win_rate_and_drawdown():
    for exit_px in (98, 101, 101):  # +2R, -1R, -1R
        jr.close_trade(jr.add_trade(base()), exit_px)
    s = jr.stats()["overall"]
    assert s["n"] == 3
    assert abs(s["total_r"]) < 1e-9
    assert abs(s["win_rate"] - 100 / 3) < 1e-6
    assert abs(s["max_drawdown_r"] - 2.0) < 1e-9


def test_sources_are_kept_separate():
    jr.close_trade(jr.add_trade(base(source="paper")), 98)
    jr.close_trade(jr.add_trade(base(source="demo_manual")), 101)
    by = jr.stats()["by_source"]
    assert by["paper"]["n"] == 1 and by["demo_manual"]["n"] == 1


def test_delete_removes_trade():
    tid = jr.add_trade(base())
    jr.delete_trade(tid)
    assert jr.trade_exists(tid) is False
