from datetime import datetime, timedelta, timezone

import pytest

from app.core import newsfeed as nf

UTC = timezone.utc


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    monkeypatch.setattr(nf, "STORE", {"status": {}, "data": {}})
    monkeypatch.setattr(nf, "CACHE", tmp_path / "c.json")


def test_upcoming_events_filters_by_impact_and_window(monkeypatch):
    now = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
    src = {"id": "ff", "name": "C", "kind": "json_calendar", "url": "https://x", "trust": "unofficial"}
    monkeypatch.setattr(nf, "load_sources", lambda: [src])
    ev = lambda t, imp, m: {"title": t, "currency": "USD", "impact": imp, "time": (now + timedelta(minutes=m)).isoformat(),
                            "forecast": "", "previous": "", "actual": "", "url": ""}
    nf.STORE["status"]["ff"] = {"ok": True, "last_success": now.isoformat(), "fetched_at": now.isoformat(), "n": 4}
    nf.STORE["data"]["ff"] = [ev("NFP", "High", 200), ev("PMI", "Medium", 100), ev("Far", "High", 3000), ev("Past", "High", -300)]
    out = nf.upcoming_events(now, 24)
    assert [e["title"] for e in out["events"]] == ["NFP"] and out["calendar_ok"] is True
    assert [e["title"] for e in nf.upcoming_events(now, 24, ("High", "Medium"))["events"]] == ["PMI", "NFP"]
