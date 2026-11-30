"""Market hours per category. Rules use the local time of a reference city, so daylight saving follows it.
Edit config/market_hours.json to change them. Pure functions, no MT5."""
import json
from datetime import timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CFG_FILE = Path(__file__).resolve().parents[2] / "config" / "market_hours.json"
UTC = timezone.utc
DAY = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}
_FOREX = {"tz": "America/New_York", "close": "Fri 17:00", "open": "Sun 17:00", "break": None}
DEFAULT = {
    "forex": dict(_FOREX),
    "metal": {"tz": "America/New_York", "close": "Fri 17:00", "open": "Sun 18:00", "break": ["17:00", "18:00"]},
    "commodity": {"tz": "America/New_York", "close": "Fri 14:00", "open": "Sun 20:00", "break": ["14:00", "20:00"]},
    "crypto": {"always": True},
    "index": dict(_FOREX),
}


def _hm(t):
    h, m = t.split(":")
    return int(h) * 60 + int(m)


def _dm(s):
    d, t = s.split()
    return DAY[d] * 1440 + _hm(t)


def load():
    try:
        d = json.loads(CFG_FILE.read_text(encoding="utf-8-sig"))["rules"]
        out = dict(DEFAULT)
        out.update(d)
        return out
    except Exception:
        return dict(DEFAULT)


def status(category, now_utc, rules=None):
    rules = rules or load()
    assumed = category not in rules
    rule = rules.get(category) or rules["forex"]
    if rule.get("always"):
        return {"open": True, "text": "OPEN (24/7)", "reopen": None, "rule": category}
    now = now_utc.astimezone(ZoneInfo(rule["tz"]))
    tmin = now.hour * 60 + now.minute
    wk = now.weekday() * 1440 + tmin
    close_m, open_m = _dm(rule["close"]), _dm(rule["open"])
    br = rule.get("break")
    base = now.replace(second=0, microsecond=0)
    note = " (hours assumed)" if assumed else ""
    if close_m <= wk < open_m:
        return {"open": False, "text": "CLOSED (weekend)" + note,
                "reopen": (base + timedelta(minutes=open_m - wk)).astimezone(UTC), "rule": category}
    if br and now.weekday() <= 3 and _hm(br[0]) <= tmin < _hm(br[1]):
        return {"open": False, "text": "CLOSED (daily break)" + note,
                "reopen": (base + timedelta(minutes=_hm(br[1]) - tmin)).astimezone(UTC), "rule": category}
    return {"open": True, "text": "OPEN" + note, "reopen": None, "rule": category}
