import json
from datetime import datetime, timedelta, timezone

import pytest

from app.core import newsfeed as nf

UTC = timezone.utc
T0 = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title>FOMC statement</title><link>https://www.federalreserve.gov/a</link><pubDate>Wed, 29 Oct 2026 18:00:00 GMT</pubDate><description>&lt;p&gt;Text here&lt;/p&gt;</description></item>
<item><title>Older item</title><link>https://www.federalreserve.gov/b</link><pubDate>Tue, 28 Oct 2026 12:00:00 GMT</pubDate></item></channel></rss>"""
RDF = b"""<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/"><item rdf:about="x"><title>Euro rates</title><link>https://e.eu/x</link><dc:date>2026-11-27T10:00:00+01:00</dc:date></item></rdf:RDF>"""
ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom item</title><link href="https://a.b/c"/><updated>2026-11-26T09:30:00Z</updated></entry></feed>"""
BOE = b"""<rss version="2.0"><channel><item><title>Bank Rate maintained</title><link>https://www.bankofengland.co.uk/x</link><pubDate>Fri, 20 Mar 2026 16:30:00 Z</pubDate></item></channel></rss>"""
EMPTY = b"""<rss version="2.0"><channel><title>x</title></channel></rss>"""
BAD = b"""<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss version="2.0"><channel><item><title>&a;</title></item></channel></rss>"""

ICS = """BEGIN:VCALENDAR
BEGIN:VEVENT
SUMMARY:Employment Situation for November 2026
DTSTART;TZID=America/New_York:20261204T083000
END:VEVENT
BEGIN:VEVENT
SUMMARY:Consumer Price Index for November 2026
DTSTART:20261210T133000Z
END:VEVENT
BEGIN:VEVENT
SUMMARY:Some Irrelevant Release
DTSTART:20261211T133000Z
END:VEVENT
BEGIN:VEVENT
SUMMARY:Employment Cost Index
DTSTART:20261212T083000
END:VEVENT
BEGIN:VEVENT
SUMMARY:Producer Price 
 Index for November 2026
DTSTART;VALUE=DATE:20261213
END:VEVENT
BEGIN:VEVENT
SUMMARY:Producer Price 
 Index for November 2026
DTSTART:20261214T133000Z
END:VEVENT
END:VCALENDAR
"""

CAL = json.dumps([
    {"title": "Non-Farm Employment Change", "country": "USD", "date": "2026-12-04T08:30:00-05:00", "impact": "High", "forecast": "160K", "previous": "150K"},
    {"title": "Bank Holiday", "country": "JPY", "date": "2026-12-04T00:00:00+09:00", "impact": "Holiday", "forecast": "", "previous": ""},
    {"title": "bad row"}, "not a dict"]).encode()

SRC = {"id": "s1", "name": "S1", "kind": "rss", "url": "https://x.example/f", "currencies": ["USD"], "trust": "official", "refresh_min": 15, "max_items": 5}


@pytest.fixture(autouse=True)
def clean(tmp_path, monkeypatch):
    monkeypatch.setattr(nf, "STORE", {"status": {}, "data": {}})
    monkeypatch.setattr(nf, "CACHE", tmp_path / "c.json")
    monkeypatch.setattr(nf, "load_profiles", lambda: {})


def test_rss_items_are_parsed_sorted_and_cleaned():
    items = nf.parse_feed(RSS)
    assert [i["title"] for i in items] == ["FOMC statement", "Older item"]
    assert items[0]["published"] == "2026-10-29T18:00:00+00:00" and items[0]["summary"] == "Text here"
    assert items[0]["url"] == "https://www.federalreserve.gov/a"


def test_other_feed_dialects():
    assert nf.parse_feed(RDF)[0]["published"] == "2026-11-27T09:00:00+00:00"
    a = nf.parse_feed(ATOM)[0]
    assert a["url"] == "https://a.b/c" and a["published"] == "2026-11-26T09:30:00+00:00"
    assert nf.parse_feed(BOE)[0]["published"] == "2026-03-20T16:30:00+00:00"


def test_feeds_that_declare_entities_are_rejected():
    with pytest.raises(ValueError):
        nf.parse_feed(BAD)


def test_ics_release_calendar():
    evs = nf.parse_ics(ICS, "America/New_York")
    by = {e["title"]: e for e in evs}
    assert by["Employment Situation for November 2026"]["time"] == "2026-12-04T13:30:00+00:00"
    assert by["Employment Situation for November 2026"]["impact"] == "High"
    assert by["Consumer Price Index for November 2026"]["time"] == "2026-12-10T13:30:00+00:00"
    assert by["Employment Cost Index"]["time"] == "2026-12-12T13:30:00+00:00" and by["Employment Cost Index"]["impact"] == "Medium"
    assert "Some Irrelevant Release" not in by
    assert len([e for e in evs if e["title"] == "Producer Price Index for November 2026"]) == 1


def test_json_calendar_skips_rows_it_cannot_read():
    evs = nf.parse_json_calendar(CAL)
    assert len(evs) == 2
    nfp = evs[0]
    assert nfp["currency"] == "USD" and nfp["impact"] == "High" and nfp["time"] == "2026-12-04T13:30:00+00:00"
    assert nfp["forecast"] == "160K" and evs[1]["impact"] == "Holiday"


def test_failure_keeps_the_last_good_data(monkeypatch):
    monkeypatch.setattr(nf, "fetch_bytes", lambda url, ua, timeout=15: RSS)
    assert nf.update_source(SRC, "ua", now=T0) is True
    first = nf.STORE["status"]["s1"]["last_success"]

    def boom(url, ua, timeout=15):
        raise OSError("down")
    monkeypatch.setattr(nf, "fetch_bytes", boom)
    assert nf.update_source(SRC, "ua", now=T0 + timedelta(minutes=30)) is False
    st = nf.STORE["status"]["s1"]
    assert st["ok"] is False and "OSError" in st["error"] and st["last_success"] == first
    assert len(nf.STORE["data"]["s1"]) == 2


def test_an_empty_feed_is_an_error_and_http_is_refused(monkeypatch):
    monkeypatch.setattr(nf, "fetch_bytes", lambda url, ua, timeout=15: EMPTY)
    assert nf.update_source(SRC, "ua", now=T0) is False
    assert "no items" in nf.STORE["status"]["s1"]["error"]
    assert nf.update_source(dict(SRC, url="http://x.example/f"), "ua", now=T0) is False
    assert "https" in nf.STORE["status"]["s1"]["error"]


def test_refresh_schedule(monkeypatch):
    assert nf.is_due(SRC, T0) is True
    monkeypatch.setattr(nf, "fetch_bytes", lambda url, ua, timeout=15: RSS)
    nf.update_source(SRC, "ua", now=T0)
    assert nf.is_due(SRC, T0 + timedelta(minutes=10)) is False
    assert nf.is_due(SRC, T0 + timedelta(minutes=16)) is True
    monkeypatch.setattr(nf, "fetch_bytes", lambda url, ua, timeout=15: (_ for _ in ()).throw(OSError("x")))
    nf.update_source(SRC, "ua", now=T0 + timedelta(hours=1))
    assert nf.is_due(SRC, T0 + timedelta(hours=1, minutes=4)) is False
    assert nf.is_due(SRC, T0 + timedelta(hours=1, minutes=6)) is True


def test_cache_survives_a_restart(monkeypatch):
    monkeypatch.setattr(nf, "fetch_bytes", lambda url, ua, timeout=15: RSS)
    nf.update_source(SRC, "ua", now=T0)
    monkeypatch.setattr(nf, "STORE", {"status": {}, "data": {}})
    nf.load_cache()
    assert nf.STORE["status"]["s1"]["ok"] is True and len(nf.STORE["data"]["s1"]) == 2


def _cal_setup(monkeypatch, events, last_success):
    src = {"id": "ff", "name": "Calendar", "kind": "json_calendar", "url": "https://x.example/c", "trust": "unofficial"}
    monkeypatch.setattr(nf, "load_sources", lambda: [src])
    nf.STORE["status"]["ff"] = {"ok": True, "last_success": last_success.isoformat(), "fetched_at": last_success.isoformat(), "n": len(events)}
    nf.STORE["data"]["ff"] = events


def test_news_gate_from_the_calendar(monkeypatch):
    now = datetime(2026, 12, 4, 13, 10, tzinfo=UTC)
    events = [{"title": "Non-Farm Employment Change", "currency": "USD", "impact": "High", "time": (now + timedelta(minutes=20)).isoformat(),
               "forecast": "", "previous": "", "actual": "", "url": ""},
              {"title": "Later event", "currency": "EUR", "impact": "Low", "time": (now + timedelta(days=3)).isoformat(),
               "forecast": "", "previous": "", "actual": "", "url": ""}]
    _cal_setup(monkeypatch, events, now - timedelta(minutes=5))
    gold = nf.news_info_for("XAUUSD", "metal", now)
    assert gold["level"] == "BLOCK" and "Non-Farm" in gold["text"]
    assert nf.news_info_for("USDJPY", "forex", now)["level"] == "BLOCK"
    assert nf.news_info_for("EURGBP", "forex", now)["level"] == "CLEAR"
    stale = now + timedelta(hours=7)
    assert nf.news_info_for("EURGBP", "forex", stale)["level"] == "NOT VERIFIED"


def test_no_calendar_data_means_not_verified(monkeypatch):
    monkeypatch.setattr(nf, "load_sources", lambda: [])
    assert nf.news_info_for("XAUUSD", "metal", T0)["level"] == "NOT VERIFIED"


def test_headlines_follow_the_markets_currencies(monkeypatch):
    srcs = [{"id": "fed", "name": "Fed", "kind": "rss", "url": "https://x", "currencies": ["USD"], "trust": "official"},
            {"id": "ecb", "name": "ECB", "kind": "rss", "url": "https://y", "currencies": ["EUR"], "trust": "official"}]
    monkeypatch.setattr(nf, "load_sources", lambda: srcs)
    nf.STORE["data"] = {"fed": [{"title": "A", "published": "2026-12-01T10:00:00+00:00", "url": "", "summary": ""}],
                        "ecb": [{"title": "B", "published": "2026-12-02T10:00:00+00:00", "url": "", "summary": ""},
                                {"title": "C", "published": "2026-12-03T10:00:00+00:00", "url": "", "summary": ""}]}
    assert [h["title"] for h in nf.headlines_for(["EUR"])] == ["C", "B"]
    assert [h["title"] for h in nf.headlines_for(["EUR", "USD"])] == ["C", "B", "A"]


def test_panel_never_claims_a_fundamental_direction(monkeypatch):
    monkeypatch.setattr(nf, "load_sources", lambda: [])
    p = nf.panel_data("XAUUSD", "metal", T0)
    assert p["bias"]["status"] == "NOT VERIFIED" and p["currencies"] == ["USD"] and p["risk"]["level"] == "NOT VERIFIED"
