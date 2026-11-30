"""Reads public feeds: official RSS (central banks, statistics offices), an official ICS release calendar and
one unofficial weekly calendar. Standard library only. Read-only: it fetches public pages and sends nothing."""
import json
import os
import re
import threading
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.analysis import newsrisk

ROOT = Path(__file__).resolve().parents[2]
CFG_FILE = ROOT / "config" / "sources.json"
FUND_FILE = ROOT / "config" / "fundamentals.json"
SETTINGS_FILE = ROOT / "config" / "settings.json"
CACHE = ROOT / "data" / "news_cache.json"
UTC = timezone.utc
MAX_BYTES = 2000000
RETRY_MIN = 5
FRESH_H = 6
LOCK = threading.RLock()
STORE = {"status": {}, "data": {}}
DEFAULT_UA = "KHANBABA-AI-Market-Analyst/1.0 (personal research tool; read-only)"
BLS_IMPACT = (("employment situation", "High"), ("consumer price index", "High"), ("producer price index", "High"),
              ("employment cost index", "Medium"), ("job openings", "Medium"), ("import and export price", "Medium"),
              ("productivity and costs", "Medium"), ("real earnings", "Medium"))
BIAS = {"status": "NOT VERIFIED",
        "text": "The feeds show what is scheduled and what officials said. They do not say whether it is good or bad for this "
                "market, and no verified source for that is connected, so no fundamental direction is claimed."}


# ---------- configuration ----------
def _cfg():
    try:
        return json.loads(CFG_FILE.read_text(encoding="utf-8-sig"))
    except Exception:
        return {"sources": []}


def load_sources():
    return [s for s in _cfg().get("sources", []) if s.get("enabled", True) and s.get("id") and s.get("url")]


def load_profiles():
    try:
        return json.loads(FUND_FILE.read_text(encoding="utf-8-sig")).get("profiles", {})
    except Exception:
        return {}


def _windows():
    try:
        s = json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig"))
    except Exception:
        s = {}
    return (int(s.get("news_before_min", 30)), int(s.get("news_after_min", 15)), int(s.get("news_ahead_min", 120)))


# ---------- fetching and parsing ----------
def _ssl_context():
    """Use the operating system's certificate verification (like a browser) when the truststore package is
    installed. It can complete certificate chains that a server sends incompletely. Verification stays ON."""
    try:
        import ssl
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return None


def fetch_bytes(url, ua, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("response too large")
    return data


def parse_dt(s):
    if not s:
        return None
    s = str(s).strip()
    try:
        d = parsedate_to_datetime(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=UTC)
        return d.astimezone(UTC)
    except Exception:
        pass
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=UTC)
        return d.astimezone(UTC)
    except Exception:
        return None


def _local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _text(el, *names):
    for ch in el:
        if _local(ch.tag) in names:
            if ch.text and ch.text.strip():
                return ch.text.strip()
            href = ch.attrib.get("href")
            if href:
                return href
    return ""


def parse_feed(data, max_items=10, summary_chars=300):
    """RSS 2.0, RSS 1.0 (RDF) and Atom. Items without a title are skipped."""
    if b"<!ENTITY" in data:
        raise ValueError("feed rejected: it declares XML entities")
    root = ET.fromstring(data)
    out = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        title = re.sub(r"\s+", " ", _text(el, "title")).strip()
        if not title:
            continue
        link = _text(el, "link")
        if not link.startswith(("http://", "https://")):
            g = _text(el, "guid")
            link = g if g.startswith(("http://", "https://")) else ""
        when = parse_dt(_text(el, "pubDate", "published", "updated", "date"))
        summ = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _text(el, "description", "summary"))).strip()[:summary_chars]
        out.append({"title": title[:300], "url": link, "published": when.isoformat() if when else None, "summary": summ})
    out.sort(key=lambda x: x["published"] or "", reverse=True)
    return out[:max_items]


def _ics_time(val, params, default_tz):
    val = val.strip()
    tzid, date_only = None, False
    for p in params:
        k, _, v = p.partition("=")
        if k.upper() == "TZID":
            tzid = v
        if k.upper() == "VALUE" and v.upper() == "DATE":
            date_only = True
    if len(val) == 8 and val.isdigit():
        date_only = True
    if date_only:
        return None  # an all-day entry has no release time
    try:
        if val.endswith("Z"):
            return datetime.strptime(val, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
        d = datetime.strptime(val, "%Y%m%dT%H%M%S")
    except ValueError:
        return None
    for name in (tzid, default_tz, "UTC"):
        if not name:
            continue
        try:
            return d.replace(tzinfo=ZoneInfo(name)).astimezone(UTC)
        except Exception:
            continue
    return None


def parse_ics(text, default_tz="UTC", rules=BLS_IMPACT):
    lines = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw.startswith((" ", "\t")) and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    events, cur = [], None
    for ln in lines:
        if ln == "BEGIN:VEVENT":
            cur = {}
        elif ln == "END:VEVENT":
            if cur is not None:
                events.append(cur)
            cur = None
        elif cur is not None and ":" in ln:
            name, _, val = ln.partition(":")
            key, *params = name.split(";")
            cur[key.upper()] = (val, params)
    out = []
    for e in events:
        title = e.get("SUMMARY", ("", []))[0].replace("\\,", ",").strip()
        dt = e.get("DTSTART")
        if not title or not dt:
            continue
        when = _ics_time(dt[0], dt[1], default_tz)
        if when is None:
            continue
        impact = "Medium"
        if rules is not None:
            impact = next((imp for key, imp in rules if key in title.lower()), None)
            if impact is None:
                continue
        out.append({"title": title[:200], "currency": "", "impact": impact, "time": when.isoformat(),
                    "forecast": "", "previous": "", "actual": "", "url": ""})
    return out


def parse_json_calendar(data):
    arr = json.loads(data.decode("utf-8"))
    if not isinstance(arr, list):
        raise ValueError("the calendar feed is not a list")
    out = []
    for e in arr:
        if not isinstance(e, dict):
            continue
        t = parse_dt(str(e.get("date", "")))
        title = str(e.get("title", "")).strip()
        if t is None or not title:
            continue
        out.append({"title": title[:200], "currency": str(e.get("country", "")).upper()[:3],
                    "impact": str(e.get("impact", "")).strip().title(), "time": t.isoformat(),
                    "forecast": str(e.get("forecast") or ""), "previous": str(e.get("previous") or ""),
                    "actual": str(e.get("actual") or ""), "url": str(e.get("url") or "")})
    return out


def fetch_source(src, ua):
    url = str(src["url"])
    if not url.startswith("https://"):
        raise ValueError("only https feeds are allowed")
    data = fetch_bytes(url, ua)
    kind = src.get("kind")
    if kind == "rss":
        return parse_feed(data, int(src.get("max_items", 10)), int(src.get("summary_chars", 300)))
    if kind == "ics":
        rules = BLS_IMPACT if src.get("impact_rules", "bls") == "bls" else None
        evs = parse_ics(data.decode("utf-8", "replace"), src.get("default_tz", "UTC"), rules)
        cur = (src.get("currencies") or [""])[0]
        for e in evs:
            e["currency"] = cur
        return evs
    if kind == "json_calendar":
        return parse_json_calendar(data)
    raise ValueError("unknown feed kind: %s" % kind)


# ---------- state ----------
def _clean_err(e):
    return "%s: %s" % (type(e).__name__, str(e)[:120])


def save_cache():
    try:
        with LOCK:
            blob = json.dumps({"status": STORE["status"], "data": STORE["data"]})
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = CACHE.with_suffix(".tmp")
        tmp.write_text(blob, encoding="utf-8")
        os.replace(str(tmp), str(CACHE))
    except Exception:
        pass


def load_cache():
    try:
        d = json.loads(CACHE.read_text(encoding="utf-8"))
        with LOCK:
            if isinstance(d.get("status"), dict) and isinstance(d.get("data"), dict):
                STORE["status"], STORE["data"] = d["status"], d["data"]
    except Exception:
        pass


def update_source(src, ua=None, now=None):
    ua = ua or _cfg().get("user_agent") or DEFAULT_UA
    now = now or datetime.now(UTC)
    sid = src["id"]
    recs, err = None, None
    try:
        recs = fetch_source(src, ua)
        if not recs:
            recs, err = None, "the feed was read but contained no items"
    except Exception as e:
        recs, err = None, _clean_err(e)
    stamp = now.isoformat(timespec="seconds")
    with LOCK:
        st = STORE["status"].setdefault(sid, {})
        st["fetched_at"] = stamp
        if err is None:
            STORE["data"][sid] = recs
            st.update(ok=True, error=None, n=len(recs), last_success=stamp)
        else:
            st.update(ok=False, error=err)
    save_cache()
    return err is None


def is_due(src, now):
    with LOCK:
        st = dict(STORE["status"].get(src["id"], {}))
    t = parse_dt(st.get("fetched_at") or "")
    if t is None:
        return True
    wait = RETRY_MIN if st.get("ok") is False else float(src.get("refresh_min", 30))
    return (now - t) >= timedelta(minutes=wait)


def refresh_due(now=None):
    now = now or datetime.now(UTC)
    n = 0
    for s in load_sources():
        if is_due(s, now):
            update_source(s, now=now)
            n += 1
    return n


def refresh_all():
    for s in load_sources():
        update_source(s)


# ---------- reading the data ----------
def collect_events(now):
    """Merged calendar events. Returns (events, calendar_ok, covered_until, checked_at)."""
    srcs = {s["id"]: s for s in load_sources()}
    with LOCK:
        status = json.loads(json.dumps(STORE["status"]))
        data = json.loads(json.dumps(STORE["data"]))
    events, cal_ok, covered, checked = [], False, None, None
    for sid, s in srcs.items():
        if s.get("kind") not in ("json_calendar", "ics"):
            continue
        ls = parse_dt((status.get(sid) or {}).get("last_success") or "")
        fresh = ls is not None and (now - ls) <= timedelta(hours=FRESH_H)
        for e in data.get(sid, []):
            t = parse_dt(e.get("time", ""))
            if t is None:
                continue
            ev = dict(e)
            ev.update(source=sid, kind=s["kind"], trust=s.get("trust", "unofficial"))
            events.append(ev)
            if s["kind"] == "json_calendar" and fresh:
                covered = t if covered is None else max(covered, t)
        if s["kind"] == "json_calendar" and fresh:
            cal_ok = True
            checked = ls if checked is None else max(checked, ls)
    cal_times = [(e["currency"], parse_dt(e["time"])) for e in events if e["kind"] == "json_calendar"]
    keep = []
    for e in events:
        if e["kind"] == "ics":
            t = parse_dt(e["time"])
            if any(c == e["currency"] and abs((t - ct).total_seconds()) <= 300 for c, ct in cal_times):
                continue
        keep.append(e)
    return keep, cal_ok, covered, (checked.isoformat() if checked else None)


def _assess_for(currencies, now):
    events, cal_ok, covered, checked = collect_events(now)
    before, after, ahead = _windows()
    coverage = cal_ok and covered is not None and covered >= now + timedelta(minutes=ahead)
    info = newsrisk.assess(events, currencies, now, coverage, before, after, ahead)
    info["currencies"] = list(currencies)
    info["checked_at"] = checked
    return info, events


def news_info_for(symbol, category, now=None):
    now = now or datetime.now(UTC)
    try:
        with LOCK:
            empty = not STORE["status"]
        if empty:
            load_cache()
        cur = newsrisk.currencies_for(symbol, category, load_profiles())
        info, _ = _assess_for(cur, now)
        return info
    except Exception as e:
        return {"level": "NOT VERIFIED", "events": [], "currencies": [], "checked_at": None,
                "text": "NOT VERIFIED: the news check failed (%s). Check an economic calendar yourself." % type(e).__name__}


def headlines_for(currencies, limit=8):
    out = []
    srcs = load_sources()
    with LOCK:
        data = json.loads(json.dumps(STORE["data"]))
    for s in srcs:
        if s.get("kind") != "rss" or not (set(s.get("currencies") or []) & set(currencies)):
            continue
        for it in data.get(s["id"], []):
            out.append(dict(it, source=s["id"], source_name=s.get("name", s["id"]), trust=s.get("trust", "official")))
    out.sort(key=lambda x: x.get("published") or "", reverse=True)
    return out[:limit]


def panel_data(symbol, category, now=None):
    now = now or datetime.now(UTC)
    with LOCK:
        empty = not STORE["status"]
    if empty:
        load_cache()
    profiles = load_profiles()
    sym = str(symbol or "").upper()
    cur = newsrisk.currencies_for(sym, category, profiles) if sym else []
    info, events = _assess_for(cur, now)
    upcoming = []
    for e in events:
        t = parse_dt(e.get("time", ""))
        if e.get("currency") in cur and e.get("impact") in ("High", "Medium", "Low") and t and t >= now - timedelta(minutes=30):
            upcoming.append({k: e.get(k) for k in ("title", "currency", "impact", "time", "forecast", "previous", "actual", "source", "trust")})
    upcoming.sort(key=lambda x: x["time"])
    srcs = load_sources()
    with LOCK:
        status = json.loads(json.dumps(STORE["status"]))
    ok_ids = set()
    table = []
    for s in srcs:
        st = status.get(s["id"], {})
        ls = parse_dt(st.get("last_success") or "")
        fresh = ls is not None and (now - ls) <= timedelta(hours=12)
        if fresh:
            ok_ids.add(s["id"])
        table.append({"id": s["id"], "name": s.get("name", s["id"]), "kind": s.get("kind"), "trust": s.get("trust", "unofficial"),
                      "currencies": s.get("currencies") or [], "ok": st.get("ok"), "last_success": st.get("last_success"),
                      "age_min": round((now - ls).total_seconds() / 60) if ls else None, "n": st.get("n"), "error": st.get("error")})
    prof = profiles.get(sym) or {}
    drivers = prof.get("drivers")
    if drivers is None:
        drivers = [{"name": "Central bank decisions for " + c,
                    "sources": [s["id"] for s in srcs if s.get("kind") == "rss" and c in (s.get("currencies") or [])]} for c in cur]
        drivers += [{"name": "Economic data for " + c, "sources": ["ff_week"]} for c in cur]
    drv = []
    for d in drivers:
        ids = [i for i in d.get("sources", []) if i in ok_ids]
        drv.append({"name": d["name"], "covered": bool(ids), "has_source": bool(d.get("sources")), "by": ids})
    return {"symbol": sym, "category": category, "currencies": cur, "risk": info, "bias": BIAS, "events": upcoming[:8],
            "headlines": headlines_for(cur), "drivers": drv, "sources": table, "now": now.isoformat(timespec="seconds")}


def upcoming_events(now=None, hours=24, impacts=("High",)):
    now = now or datetime.now(UTC)
    with LOCK:
        empty = not STORE["status"]
    if empty:
        load_cache()
    events, cal_ok, covered, checked = collect_events(now)
    end = now + timedelta(hours=hours)
    out = []
    for e in events:
        t = parse_dt(e.get("time", ""))
        if t and now - timedelta(hours=2) <= t <= end and e.get("impact") in impacts:
            out.append({k: e.get(k) for k in ("title", "currency", "impact", "time", "forecast", "previous", "actual", "source", "trust")})
    out.sort(key=lambda x: x["time"])
    return {"events": out, "calendar_ok": cal_ok, "covered_until": covered.isoformat() if covered else None,
            "checked_at": checked, "hours": hours, "now": now.isoformat(timespec="seconds")}


# END OF FILE
