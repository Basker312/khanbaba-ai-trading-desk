from datetime import datetime, timezone

from app.analysis import radar as rd

IV = {"near": 10, "watch": 30, "far": 60, "closed": 1800}


def fake(decision="BUY SETUP", direction="BUY", score=74.0, in_zone=True, zone=True, blockers=None, conf_pts=10.0):
    plan = {"direction": direction, "entry": 100.0, "stop": 98.0,
            "zone": {"tf": "H1", "bottom": 99.0, "top": 101.0} if zone else None, "in_zone": in_zone,
            "targets": [["Prev day high", 106.0], ["2R estimate", 104.0]], "rr": 3.0}
    return {"symbol": "XAUUSD", "digits": 2, "decision": decision, "grade": "B (caution)", "score": score,
            "direction": direction, "price": 100.0, "plan": plan if direction else None, "blockers": blockers or [],
            "atrs": {"H1": 4.0, "M15": 2.0}, "now": datetime(2026, 11, 29, 6, 0, tzinfo=timezone.utc),
            "components": [{"key": "confirmation", "max": 15, "points": conf_pts},
                           {"key": "entry", "max": 15, "points": 5}, {"key": "htf", "max": 15, "points": 15},
                           {"key": "news", "max": 5, "points": 0}]}


def test_ready_has_targets_in_r_and_flags_estimates():
    s = rd.classify(fake())
    assert s["tier"] == "READY" and s["need"] == []
    assert s["plan"]["targets"][0]["r"] == 3.0 and s["plan"]["targets"][0]["estimate"] is False
    assert s["plan"]["targets"][1]["estimate"] is True and s["atr_h1"] == 4.0
    assert s["analyzed_at"].startswith("2026-11-29")


def test_near_says_what_is_missing():
    s = rd.classify(fake(decision="WAIT FOR CONFIRMATION", in_zone=False, conf_pts=3.0))
    assert s["tier"] == "NEAR"
    assert "price to reach the entry zone" in s["need"] and "M15 and M5 to confirm" in s["need"]


def test_watch_needs_a_higher_score():
    s = rd.classify(fake(decision="NO TRADE", score=62.0))
    assert s["tier"] == "WATCH" and "needs 70" in s["need"][-1] and "weakest" in s["need"][-1]


def test_idle_cases():
    assert rd.classify(fake(decision="NO TRADE", score=40.0))["tier"] == "IDLE"
    assert rd.classify(fake(decision="NO TRADE", score=65.0, blockers=["Risk-to-reward only 1.2R"]))["tier"] == "IDLE"
    s = rd.classify(fake(decision="NO TRADE", direction=None, score=None))
    assert s["tier"] == "IDLE" and "disagree" in s["idle_reason"] and s["plan"] is None


def test_no_zone_is_reported():
    s = rd.classify(fake(decision="WAIT FOR CONFIRMATION", zone=False, in_zone=False))
    assert "an entry zone near price" in s["need"]


def test_pick_next_prefers_unseen_then_overdue():
    assert rd.pick_next(1000, ["A", "B"], {"A": 999}, {}, IV) == "B"
    assert rd.pick_next(1000, ["A", "B"], {"A": 999.5, "B": 999.9}, {}, IV) is None
    assert rd.pick_next(1000, ["A", "B"], {"A": 900, "B": 930}, {}, IV) == "A"


def test_pick_next_checks_near_markets_more_often():
    assert rd.pick_next(1000, ["A"], {"A": 985}, {"A": "NEAR"}, IV) == "A"
    assert rd.pick_next(1000, ["A"], {"A": 985}, {"A": "IDLE"}, IV) is None


def test_pick_next_closed_markets_are_checked_rarely_and_focus_often():
    assert rd.pick_next(1000, ["A"], {"A": 900}, {}, IV, closed={"A"}) is None
    assert rd.pick_next(1000, ["A", "B"], {"A": 985, "B": 985}, {}, IV, focus="B") == "B"
