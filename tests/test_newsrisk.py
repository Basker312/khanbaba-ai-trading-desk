from datetime import datetime, timedelta, timezone

from app.analysis import newsrisk as nr

UTC = timezone.utc
NOW = datetime(2026, 12, 4, 13, 10, tzinfo=UTC)


def ev(title, cur, impact, minutes):
    return {"title": title, "currency": cur, "impact": impact, "time": (NOW + timedelta(minutes=minutes)).isoformat(),
            "forecast": "", "previous": ""}


def level(events, cur, covered=True):
    return nr.assess(events, cur, NOW, covered)["level"]


def test_block_window_is_30_before_to_15_after():
    nfp = lambda m: [ev("Non-Farm Employment Change", "USD", "High", m)]
    assert level(nfp(20), ["USD"]) == "BLOCK"
    assert level(nfp(30), ["USD"]) == "BLOCK"
    assert level(nfp(-10), ["USD"]) == "BLOCK"
    assert level(nfp(-20), ["USD"]) == "CLEAR"
    assert level(nfp(31), ["USD"]) == "WARN"
    assert level(nfp(110), ["USD"]) == "WARN"
    assert level(nfp(210), ["USD"]) == "CLEAR"


def test_other_currencies_and_low_impact_do_not_block():
    assert level([ev("x", "USD", "High", 10)], ["EUR"]) == "CLEAR"
    assert level([ev("x", "USD", "Low", 10)], ["USD"]) == "CLEAR"
    assert level([ev("x", "USD", "Holiday", 10)], ["USD"]) == "CLEAR"


def test_medium_impact_only_warns():
    assert level([ev("PMI", "EUR", "Medium", 10)], ["EUR"]) == "WARN"
    assert level([ev("PMI", "EUR", "Medium", 60)], ["EUR"]) == "CLEAR"


def test_unverified_when_the_calendar_is_missing_but_a_known_event_still_blocks():
    assert level([], ["USD"], covered=False) == "NOT VERIFIED"
    assert level([ev("CPI", "USD", "High", 5)], ["USD"], covered=False) == "BLOCK"
    assert level([ev("CPI", "USD", "High", 600)], ["USD"], covered=False) == "NOT VERIFIED"


def test_text_names_the_event_and_the_next_events_are_listed():
    out = nr.assess([ev("CPI", "USD", "High", 20), ev("PMI", "USD", "Medium", 90)], ["USD"], NOW, True)
    assert "CPI" in out["text"] and "in 20 min" in out["text"]
    assert [e["title"] for e in out["events"]] == ["CPI", "PMI"] and out["events"][0]["minutes"] == 20


def test_currencies_for_markets():
    assert nr.currencies_for("XAUUSD", "metal") == ["USD"]
    assert nr.currencies_for("EURUSD", "forex") == ["EUR", "USD"]
    assert nr.currencies_for("GBPJPY", "forex") == ["GBP", "JPY"]
    assert nr.currencies_for("BTCUSD", "crypto") == ["USD"]
    assert nr.currencies_for("ETHBTC", "crypto") == ["USD"]
    assert nr.currencies_for("XCUUSD", "commodity", {"XCUUSD": {"currencies": ["USD", "CNY"]}}) == ["USD", "CNY"]
