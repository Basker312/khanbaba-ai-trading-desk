"""Trading session clock. Uses real timezones, so daylight saving is automatic."""
import json
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CONFIG_FILE = Path(__file__).resolve().parents[2] / "config" / "sessions.json"
UTC = timezone.utc
NY = ZoneInfo("America/New_York")


def load_config():
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))


def _hm(text):
    h, m = text.split(":")
    return time(int(h), int(m))


def fmt_delta(delta):
    total = max(int(delta.total_seconds() // 60), 0)
    days, rem = divmod(total, 1440)
    hours, minutes = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def session_windows(spec, now_utc, days_back=1, days_ahead=8):
    tz = ZoneInfo(spec["tz"])
    today = now_utc.astimezone(tz).date()
    out = []
    for d in range(-days_back, days_ahead + 1):
        day = today + timedelta(days=d)
        if day.weekday() >= 5:  # skip Saturday and Sunday
            continue
        start = datetime.combine(day, _hm(spec["start"]), tzinfo=tz).astimezone(UTC)
        end = datetime.combine(day, _hm(spec["end"]), tzinfo=tz).astimezone(UTC)
        out.append((start, end))
    return out


def overlaps(a_windows, b_windows):
    out = []
    for a_s, a_e in a_windows:
        for b_s, b_e in b_windows:
            s, e = max(a_s, b_s), min(a_e, b_e)
            if s < e:
                out.append((s, e))
    return sorted(out)


def status_of(windows, now_utc):
    for s, e in windows:
        if s <= now_utc < e:
            return {"active": True, "start": s, "end": e}
    upcoming = [w for w in windows if w[0] > now_utc]
    s, e = upcoming[0] if upcoming else (None, None)
    return {"active": False, "start": s, "end": e}


def forex_status(now_utc):
    """Standard forex week: opens Sunday 17:00 New York, closes Friday 17:00 New York.
    Approximate. Your broker's exact hours can differ slightly."""
    ny = now_utc.astimezone(NY)
    wd, t = ny.weekday(), ny.time()
    closed = wd == 5 or (wd == 4 and t >= time(17, 0)) or (wd == 6 and t < time(17, 0))
    if not closed:
        return {"open": True, "text": "OPEN (standard forex week)"}
    days_to_sunday = (6 - wd) % 7
    reopen = datetime.combine(ny.date() + timedelta(days=days_to_sunday), time(17, 0), tzinfo=NY)
    return {"open": False, "reopen": reopen.astimezone(UTC),
            "text": "CLOSED (weekend)"}


def get_report(now_utc=None):
    cfg = load_config()
    now = now_utc or datetime.now(UTC)
    clocks = {label: now.astimezone(ZoneInfo(tz)) for label, tz in cfg["clocks"].items()}
    wins = {name: session_windows(spec, now) for name, spec in cfg["sessions"].items()}
    sessions = {name: status_of(w, now) for name, w in wins.items()}
    overlap = status_of(overlaps(wins["London"], wins["New York"]), now)
    return {"now": now, "display_tz": ZoneInfo(cfg["display_timezone"]), "clocks": clocks,
            "sessions": sessions, "overlap": overlap, "forex": forex_status(now)}
