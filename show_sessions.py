from app.analysis.sessions import get_report, fmt_delta

r = get_report()
now, tz = r["now"], r["display_tz"]

print("CLOCKS")
for name, t in r["clocks"].items():
    print(f"  {name:<10}{t:%a %d %b %Y  %H:%M}   ({t.tzname()})")

print("\nFOREX MARKET:", r["forex"]["text"])
if not r["forex"]["open"]:
    when = r["forex"]["reopen"].astimezone(tz)
    print(f"  Reopens {when:%a %H:%M} Pakistan time, in {fmt_delta(r['forex']['reopen'] - now)}")


def describe(name, s):
    if s["active"]:
        return f"  {name:<10}OPEN    closes {s['end'].astimezone(tz):%a %H:%M} PKT, in {fmt_delta(s['end'] - now)}"
    return f"  {name:<10}CLOSED  opens  {s['start'].astimezone(tz):%a %H:%M} PKT, in {fmt_delta(s['start'] - now)}"


print("\nSESSIONS (times in Pakistan time)")
for name, s in r["sessions"].items():
    print(describe(name, s))
print(describe("Overlap", r["overlap"]) + "   (London + New York)")

active = [n for n, s in r["sessions"].items() if s["active"]]
print("\nNOW:", ", ".join(active) if active else "no major session open (low liquidity)")
if r["overlap"]["active"]:
    print("London/New York overlap is active: typically the busiest window.")
