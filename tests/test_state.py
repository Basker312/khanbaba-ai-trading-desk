from app.analysis import radar as rd
from app.analysis.state import final_state

PLAN = {"entry": 1.0}


def test_each_state():
    assert final_state("BUY SETUP", "BUY", 74, [], PLAN, []) == "READY"
    assert final_state("WAIT FOR CONFIRMATION", "SELL", 65, [], PLAN, []) == "NEAR"
    assert final_state("NO TRADE", "SELL", 62, [], PLAN, []) == "WATCH"
    assert final_state("NO TRADE", "SELL", 62, ["Risk-to-reward only 1.2R"], PLAN, []) == "NO TRADE"
    assert final_state("NO TRADE", "SELL", 50, [], PLAN, []) == "NO TRADE"
    assert final_state("NO TRADE", None, None, [], None, []) == "NO TRADE"
    assert final_state("BUY SETUP", "BUY", 90, [], PLAN, ["No new price for 40 min"]) == "DATA ERROR"


def test_never_ready_without_a_setup_decision():
    for dec in ("NO TRADE", "WAIT FOR CONFIRMATION"):
        for score in (0, 59, 60, 99):
            for blockers in ([], ["x"]):
                assert final_state(dec, "BUY", score, blockers, PLAN, []) != "READY"


def test_radar_follows_the_engine_state():
    plan = {"direction": "BUY", "entry": 100.0, "stop": 98.0, "zone": None, "in_zone": False, "targets": [], "rr": 2.0}
    r = {"symbol": "X", "digits": 2, "decision": "BUY SETUP", "grade": "B", "score": 74.0, "direction": "BUY",
         "price": 100.0, "plan": plan, "blockers": [], "atrs": {}, "now": None, "components": [], "state": "NO TRADE"}
    assert rd.classify(r)["tier"] == "IDLE"
    r["state"] = "DATA ERROR"
    r["data_errors"] = ["No new price for 40 min while the market is open"]
    out = rd.classify(r)
    assert out["tier"] == "IDLE" and out["idle_reason"].startswith("DATA ERROR")
    r["state"] = "READY"
    assert rd.classify(r)["tier"] == "READY"
