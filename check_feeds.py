from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.core import newsfeed as nf

PKT = ZoneInfo("Asia/Karachi")
ua = nf._cfg().get("user_agent") or nf.DEFAULT_UA
print("Reading each configured feed from this PC (read-only) ...\n")
ok_count, srcs = 0, nf.load_sources()
for s in srcs:
    good = nf.update_source(s, ua)
    st = nf.STORE["status"][s["id"]]
    mark = "OK  " if good else "FAIL"
    ok_count += good
    print(f"[{mark}] {s['id']:<13} {s.get('trust', ''):<10} {s['name']}")
    if not good:
        print(f"        problem: {st.get('error')}")
        continue
    recs = nf.STORE["data"][s["id"]]
    if s["kind"] == "rss":
        top = recs[0]
        when = nf.parse_dt(top["published"])
        print(f"        {len(recs)} items. Latest: {top['title'][:90]}")
        print(f"        published {when.astimezone(PKT):%a %d %b %H:%M} PKT" if when else "        (no publication time)")
    else:
        times = sorted(nf.parse_dt(e["time"]) for e in recs)
        print(f"        {len(recs)} events from {times[0].astimezone(PKT):%a %d %b %H:%M} to {times[-1].astimezone(PKT):%a %d %b %H:%M} PKT")
print(f"\n{ok_count} of {len(srcs)} feeds are reachable and readable from this PC.\n")
now = datetime.now(timezone.utc)
for sym, cat in (("XAUUSD", "metal"), ("EURUSD", "forex"), ("GBPUSD", "forex"), ("BTCUSD", "crypto")):
    info = nf.news_info_for(sym, cat, now)
    print(f"{sym:<7} news risk: {info['level']:<13} {info['text']}")
    for e in info.get("events", [])[:2]:
        print(f"          next: {e['title']} ({e['currency']}, {e['impact']}) at {nf.parse_dt(e['time']).astimezone(PKT):%a %d %b %H:%M} PKT")
