import sys
from zoneinfo import ZoneInfo

import MetaTrader5 as mt5

from app.core.mt5_data import connect, load_watchlist
from app.analysis.analyze import analyze_symbol

symbol = sys.argv[1].upper() if len(sys.argv) > 1 else "XAUUSD"
category = next((i["category"] for i in load_watchlist() if i["name"] == symbol), "forex")
connect()
r = analyze_symbol(symbol, category)
d = r["digits"]


def f(v):
    return "-" if v is None else f"{v:.{d}f}"


pkt = r["now"].astimezone(ZoneInfo("Asia/Karachi"))
st = r["struct"]
line = "=" * 60
print(line)
print(f"MARKET\n  Symbol: {symbol}   Price: {f(r['price'])}")
print(f"  Sessions open: {', '.join(r['active_sessions']) or 'none'}{'  (OVERLAP)' if r['overlap'] else ''}")
print(f"  Analysis time: {pkt:%a %d %b %H:%M} Pakistan time   Market: {r['market_text']}")

print("\nDIRECTION")
print("  Higher TF:  " + "  ".join(f"{tf} {st[tf]['bias']}" for tf in ("W1", "D1", "H4")))
print("  Intraday:   " + "  ".join(f"{tf} {st[tf]['bias']}" for tf in ("H1", "M15", "M5")))
print(f"  H1 structure: {st['H1']['pattern']} | event: {st['H1']['event']}")
print(f"  Momentum: RSI(H1) {r['rsi_h1']:.0f}")

print("\nKEY LEVELS")
p = r["prev"]
if p["day"]:
    print(f"  Prev day  high {f(p['day']['high'])}  low {f(p['day']['low'])}")
if p["week"]:
    print(f"  Prev week high {f(p['week']['high'])}  low {f(p['week']['low'])}")
print(f"  H4 swing high {f(st['H4']['last_high'])}  low {f(st['H4']['last_low'])}")

plan = r["plan"]
print("\nTRADE PLAN")
if plan is None:
    print("  No plan: direction unclear.")
else:
    z = plan["zone"]
    print(f"  Direction: {plan['direction']}")
    if z:
        print(f"  Entry zone: {f(z['bottom'])} to {f(z['top'])}  ({z['tf']} fair value gap)"
              f"{'  <- price is inside now' if plan['in_zone'] else '  <- price has NOT reached it'}")
    print(f"  Entry (reference): {f(plan['entry'])}")
    print(f"  Stop loss: {f(plan['stop'])}")
    for i, (name, lvl) in enumerate(plan["targets"], 1):
        extra = f"  (~${plan['profits'][i-1]:.2f})" if plan["profits"] else ""
        print(f"  TP{i}: {f(lvl)}  [{name}]  {abs(lvl - plan['entry']) / abs(plan['entry'] - plan['stop']):.2f}R{extra}")
    print(f"  Risk-to-reward (to farthest real target): {plan['rr']:.2f}R")
    ps = plan["size"]
    print(f"\nRISK  (balance {plan['balance']:.2f} USD, risk {plan['risk_percent']}%)")
    if ps is None:
        print("  Could not calculate position size.")
    elif ps["ok"]:
        print(f"  Risk amount ${ps['risk_amount']:.2f} -> position size {ps['lots']} lots")
    else:
        print(f"  Risk budget ${ps['risk_amount']:.2f} is too small for this stop: the minimum lot "
              f"({ps['min_lot']}) would risk ${ps['risk_at_min_lot']:.2f}. Do NOT size up to fit.")

if r["components"]:
    print(f"\nSETUP SCORE: {r['score']} / 100   Grade: {r['grade']}")
    for c in r["components"]:
        print(f"  {c['label']:<30}{c['points']:>5.1f} / {c['max']:<3} {c['note']}")
    print("  (A score is a checklist result, NOT a probability. The strategy is not backtested.)")

print(f"\nNEWS RISK\n  {r['news']}")
if r["blockers"]:
    print("\nBLOCKERS")
    for b in r["blockers"]:
        print(f"  - {b}")
if r.get("invalid"):
    print(f"\nINVALIDATION\n  This idea is invalid on {r['invalid']}.")
print(f"\nFINAL DECISION: {r['decision']}")
print(line)
mt5.shutdown()


