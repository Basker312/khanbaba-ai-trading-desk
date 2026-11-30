"""News risk logic. Pure functions, no network. It decides only from verified calendar events."""
from datetime import datetime, timezone

CURRENCIES = {"USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF", "CNY"}


def currencies_for(symbol, category, profiles=None):
    sym = str(symbol or "").upper()
    prof = (profiles or {}).get(sym) or {}
    if prof.get("currencies"):
        return list(prof["currencies"])
    cur = []
    for part in (sym[:3], sym[3:6]):
        if part in CURRENCIES and part not in cur:
            cur.append(part)
    if not cur or category in ("metal", "crypto", "commodity"):
        if "USD" not in cur:
            cur.append("USD")
    return cur


def _dt(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _when(d):
    return ("in %d min" % round(d)) if d >= 0 else ("%d min ago" % round(-d))


def assess(events, currencies, now, coverage_ok, before_min=30, after_min=15, ahead_min=120):
    """BLOCK: a high-impact event is within the window. WARN: one is coming soon (or a medium one is on).
    NOT VERIFIED: the calendar is missing or does not cover the next hours. CLEAR: covered and nothing found."""
    rel = []
    for e in events:
        if e.get("currency") not in currencies or e.get("impact") not in ("High", "Medium"):
            continue
        t = _dt(e.get("time"))
        if t is None:
            continue
        rel.append(((t - now).total_seconds() / 60.0, e))
    rel.sort(key=lambda x: abs(x[0]))
    block = [(d, e) for d, e in rel if e["impact"] == "High" and -after_min <= d <= before_min]
    warn = [(d, e) for d, e in rel
            if (e["impact"] == "High" and before_min < d <= ahead_min) or
               (e["impact"] == "Medium" and -after_min <= d <= before_min)]
    nxt = [dict(e, minutes=round(d)) for d, e in sorted(rel, key=lambda x: x[0]) if d >= -after_min][:3]
    win = {"before": before_min, "after": after_min, "ahead": ahead_min}
    if block:
        d, e = block[0]
        return {"level": "BLOCK", "events": nxt, "window": win,
                "text": "High-impact news: %s (%s) %s. Entries are blocked from %d min before to %d min after." % (
                    e.get("title"), e.get("currency"), _when(d), before_min, after_min)}
    if warn:
        d, e = warn[0]
        return {"level": "WARN", "events": nxt, "window": win,
                "text": "News soon: %s (%s) %s (%s impact)." % (e.get("title"), e.get("currency"), _when(d), str(e["impact"]).lower())}
    if not coverage_ok:
        return {"level": "NOT VERIFIED", "events": nxt, "window": win,
                "text": "NOT VERIFIED: the calendar feed is unavailable or does not cover the next %d hours. Check an economic calendar yourself." % (ahead_min // 60)}
    return {"level": "CLEAR", "events": nxt, "window": win,
            "text": "No high-impact event for %s in the next %d hours (verified from the calendar feed)." % ("/".join(currencies), ahead_min // 60)}


# END OF FILE
