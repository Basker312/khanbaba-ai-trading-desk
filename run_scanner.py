import MetaTrader5 as mt5

from app.core.mt5_data import connect, load_watchlist
from app.analysis.analyze import analyze_symbol, load_settings

connect()
settings = load_settings()
rows = []
for item in load_watchlist():
    sym = item["name"]
    try:
        r = analyze_symbol(sym, item["category"], settings)
        rows.append((r["score"] if r["score"] is not None else -1, sym, r))
    except Exception as e:
        rows.append((-2, sym, {"decision": f"error: {e}", "grade": "-", "direction": None, "blockers": []}))

rows.sort(key=lambda x: x[0], reverse=True)
print(f"{'#':<3}{'Symbol':<9}{'Direction':<10}{'Score':>6}  {'Grade':<13}{'Decision':<24}Why")
for i, (score, sym, r) in enumerate(rows, 1):
    s = "-" if score < 0 else f"{score:.1f}"
    why = r["blockers"][0] if r.get("blockers") else ""
    print(f"{i:<3}{sym:<9}{str(r.get('direction') or '-'):<10}{s:>6}  {str(r['grade']):<13}{r['decision']:<24}{why}")
print("\nNo trade is an acceptable result. News is unverified for every row.")
mt5.shutdown()
