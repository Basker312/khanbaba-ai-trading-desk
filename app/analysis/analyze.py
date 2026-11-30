"""Orchestrator: collects data, scores the setup, produces ONE decision.
Analysis only. This module contains no trading functions."""
import json
from datetime import datetime, timezone
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

from app.core.mt5_data import get_candles, get_price
from app.analysis.indicators import atr, rsi
from app.analysis.structure import analyze_structure
from app.analysis.levels import prior_levels, equal_levels, find_fvgs, closed_only
from app.analysis.sessions import get_report
from app.core.newsfeed import news_info_for
from app.analysis.state import final_state
from app.analysis import markethours
from app.analysis.risk import position_size, value_of_move

SETTINGS_FILE = Path(__file__).resolve().parents[2] / "config" / "settings.json"
UTC = timezone.utc
LABELS = {
    "structure": "Market Structure (H1)",
    "htf": "Higher Timeframe Alignment",
    "liquidity": "Liquidity",
    "entry": "Entry Zone",
    "confirmation": "Confirmation (M15/M5)",
    "session": "Session Timing",
    "rr": "Risk-to-Reward",
    "news": "News Risk",
}


def load_settings():
    return json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig"))


def dir_of(bias):
    if bias.startswith("Bullish"):
        return "BUY"
    if bias.startswith("Bearish"):
        return "SELL"
    return "NEUTRAL"


def analyze_symbol(symbol, category="forex", settings=None):
    s = settings or load_settings()
    info = mt5.symbol_info(symbol)
    if info is None:
        raise RuntimeError(f"{symbol} not found at this broker")
    now = datetime.now(UTC)
    quote = get_price(symbol)
    if quote is None:
        raise RuntimeError(f"No price for {symbol}")
    price = float(quote["bid"])
    tick_age = (now - quote["time"].to_pydatetime().replace(tzinfo=UTC)).total_seconds() / 60

    tfs = ["W1", "D1", "H4", "H1", "M15", "M5"]
    now_srv = pd.Timestamp(now.replace(tzinfo=None)) + pd.Timedelta(hours=s.get("server_utc_offset_hours", 0))
    frames = {tf: closed_only(get_candles(symbol, tf, 300), tf, quote["time"], now_srv) for tf in tfs}
    struct = {tf: analyze_structure(frames[tf]) for tf in tfs}
    atrs = {tf: float(atr(frames[tf]).iloc[-1]) for tf in tfs}
    rsi_h1 = float(rsi(frames["H1"]["close"]).iloc[-1])
    prev = {label: prior_levels(get_candles(symbol, tf, 10), tf, quote["time"], now_srv)
            for tf, label in (("D1", "day"), ("W1", "week"), ("MN1", "month"))}

    sess = get_report(now)
    news_info = news_info_for(symbol, category, now)
    active = [n for n, x in sess["sessions"].items() if x["active"]]
    ms = markethours.status(category, now)
    market_open = ms["open"]
    market_text = ms["text"]

    result = {
        "symbol": symbol, "category": category, "digits": info.digits, "price": price,
        "now": now, "market_text": market_text, "market": {"open": market_open, "reopen": ms["reopen"], "rule": ms["rule"]}, "active_sessions": active,
        "overlap": sess["overlap"]["active"], "struct": struct, "atrs": atrs,
        "rsi_h1": rsi_h1, "prev": prev, "tick_age": tick_age,
        "news": news_info["text"], "news_status": news_info,
    }

    # ---- Direction: Daily and 4H must agree ----
    d1, h4 = dir_of(struct["D1"]["bias"]), dir_of(struct["H4"]["bias"])
    direction = d1 if d1 == h4 and d1 != "NEUTRAL" else None
    result["direction"] = direction

    blockers = []
    data_errors = []
    if not market_open:
        blockers.append("Market is closed")
    if news_info["level"] == "BLOCK":
        blockers.append(news_info["text"])
    if market_open and tick_age > 180:
        blockers.append(f"No new price for {tick_age / 60:.1f} hours: the market is probably closed (holiday or special hours)")
    elif tick_age > 30 and market_open:
        blockers.append(f"Price data looks stale (last tick {tick_age:.0f} min ago)")
        data_errors.append(f"No new price for {tick_age:.0f} min while the market is open")
    if direction is None:
        blockers.append("Daily and 4H structure do not agree on a direction")
        result.update({"decision": "NO TRADE", "blockers": blockers, "components": [],
                       "score": None, "grade": "NO TRADE", "plan": None,
                       "state": final_state("NO TRADE", None, None, blockers, None, data_errors), "data_errors": data_errors})
        return result

    # ---- Entry zone (fair value gap in the trade direction) ----
    atr15, atr1h = atrs["M15"], atrs["H1"]
    want = "Bullish" if direction == "BUY" else "Bearish"
    zones = []
    for tf in ("H1", "M15"):
        for g in find_fvgs(frames[tf], atrs[tf]):
            if g["type"] != want:
                continue
            mid = (g["top"] + g["bottom"]) / 2
            right_side = (mid <= price + 0.25 * atr15 if direction == "BUY" else mid >= price - 0.25 * atr15) and abs(mid - price) <= 2 * atr1h and (g["top"] <= struct["H1"]["last_high"] if direction == "SELL" and struct["H1"]["last_high"] else g["bottom"] >= struct["H1"]["last_low"] if direction == "BUY" and struct["H1"]["last_low"] else True)
            if right_side:
                zones.append({**g, "tf": tf, "mid": mid})
    zones.sort(key=lambda z: abs(z["mid"] - price))
    zone = zones[0] if zones else None
    in_zone = bool(zone) and zone["bottom"] - 0.25 * atr15 <= price <= zone["top"] + 0.25 * atr15
    near_zone = bool(zone) and abs(zone["mid"] - price) <= atr1h
    entry = price if (zone is None or in_zone) else zone["mid"]

    # ---- Stop-loss ----
    m15 = struct["M15"]
    if direction == "SELL":
        swing = m15["last_high"] if m15["last_high"] else entry + 2 * atr15
        stop = max(swing + 0.5 * atr15, entry + atr15)
    else:
        swing = m15["last_low"] if m15["last_low"] else entry - 2 * atr15
        stop = min(swing - 0.5 * atr15, entry - atr15)
    risk_dist = abs(stop - entry)

    # ---- Targets: real liquidity/structure levels first, R-multiples only to fill ----
    eq_h1 = equal_levels(frames["H1"], atrs["H1"])
    cand = []
    side = "low" if direction == "SELL" else "high"
    for label, key in (("Prev day", "day"), ("Prev week", "week"), ("Prev month", "month")):
        if prev[key]:
            cand.append((f"{label} {side}", prev[key][side]))
    cand.append(("H1 swing " + side, struct["H1"]["last_" + side]))
    cand.append(("H4 swing " + side, struct["H4"]["last_" + side]))
    for e in eq_h1[side]:
        if not e["swept"]:
            cand.append((f"Equal {side}s (H1)", e["level"]))
    cand = [(n, float(v)) for n, v in cand if v is not None]
    if direction == "SELL":
        cand = [c for c in cand if c[1] <= entry - risk_dist]
    else:
        cand = [c for c in cand if c[1] >= entry + risk_dist]
    targets = []
    for label, lvl in sorted(cand, key=lambda c: abs(c[1] - entry)):
        if all(abs(lvl - t[1]) > 0.25 * atr1h for t in targets):
            targets.append((label, lvl))
        if len(targets) == 3:
            break
    real_targets = len(targets)
    for mult in (2, 3, 4):
        if len(targets) >= 3:
            break
        lvl = entry - mult * risk_dist if direction == "SELL" else entry + mult * risk_dist
        if all(abs(lvl - t[1]) > 0.25 * atr1h for t in targets):
            targets.append((f"{mult}R estimate", lvl))
    targets.sort(key=lambda t: abs(t[1] - entry))
    real = [t for t in targets if "estimate" not in t[0]]; ref = real[-1] if real else targets[0]
    rr = abs(ref[1] - entry) / risk_dist if real else 0.0

    # ---- Liquidity sweep ----
    recent = frames["M15"].iloc[-64:]
    last_close = float(frames["M15"]["close"].iloc[-1])
    swept = False
    if prev["day"]:
        if direction == "SELL":
            swept = bool((recent["high"] > prev["day"]["high"]).any()) and last_close < prev["day"]["high"]
        else:
            swept = bool((recent["low"] < prev["day"]["low"]).any()) and last_close > prev["day"]["low"]
    opp = "high" if direction == "SELL" else "low"
    if any(e["swept"] for e in eq_h1[opp]):
        swept = True

    # ---- Premium / discount from the H4 swing range ----
    hi, lo = struct["H4"]["last_high"], struct["H4"]["last_low"]
    pd_ok, pd_note = False, "no H4 range"
    if hi and lo:
        mid = (hi + lo) / 2
        pd_ok = price > mid if direction == "SELL" else price < mid
        pd_note = ("in premium (good for sells)" if direction == "SELL" else "in discount (good for buys)") if pd_ok \
            else "not in the favourable half of the H4 range"

    # ---- Score components: each returns a fraction 0..1, times its weight ----
    w = s["weights"]
    h1_dir = dir_of(struct["H1"]["bias"])
    frac, notes = {}, {}
    frac["structure"] = 1.0 if h1_dir == direction else (0.4 if h1_dir == "NEUTRAL" else 0.0)
    notes["structure"] = f"H1 is {struct['H1']['bias']} ({struct['H1']['pattern']})"
    htf_count = sum(dir_of(struct[tf]["bias"]) == direction for tf in ("W1", "D1", "H4"))
    frac["htf"] = htf_count / 3
    notes["htf"] = f"{htf_count} of 3 (W1, D1, H4) agree with {direction}"
    frac["liquidity"] = (0.5 if swept else 0) + (0.5 if real_targets >= 1 else 0)
    notes["liquidity"] = ("opposite-side liquidity swept; " if swept else "no recent liquidity sweep; ") + \
        (f"{real_targets} real target level(s)" if real_targets else "no real target levels (estimates only)")
    fvg_part = 1.0 if in_zone else (0.5 if near_zone else 0.0)
    frac["entry"] = (2 / 3) * fvg_part + (1 / 3) * (1.0 if pd_ok else 0.0)
    notes["entry"] = (f"price {'inside' if in_zone else 'near' if near_zone else 'away from'} "
                      f"{'the ' + zone['tf'] + ' FVG' if zone else 'any matching FVG'}; {pd_note}")
    m15_ok = dir_of(struct["M15"]["bias"]) == direction
    m5_ok = dir_of(struct["M5"]["bias"]) == direction
    rsi_ok = rsi_h1 > 30 if direction == "SELL" else rsi_h1 < 70
    frac["confirmation"] = (8 if m15_ok else 0) / 15 + (4 if m5_ok else 0) / 15 + (3 if rsi_ok else 0) / 15
    notes["confirmation"] = (f"M15 {'agrees' if m15_ok else 'does not agree'}, "
                             f"M5 {'agrees' if m5_ok else 'does not agree'}, RSI(H1) {rsi_h1:.0f}"
                             f"{'' if rsi_ok else ' (stretched)'}")
    if not market_open:
        frac["session"], notes["session"] = 0.0, "market closed"
    elif result["overlap"]:
        frac["session"], notes["session"] = 1.0, "London/New York overlap"
    elif "London" in active or "New York" in active:
        frac["session"], notes["session"] = 0.6, "/".join(active) + " session open"
    elif "Asian" in active:
        frac["session"], notes["session"] = 0.3, "Asian session only (usually quieter)"
    else:
        frac["session"], notes["session"] = 0.0, "no major session open"
    frac["rr"] = 1.0 if rr >= 3 else 0.7 if rr >= 2 else 0.4 if rr >= 1.5 else 0.0
    notes["rr"] = f"{rr:.2f}R to {ref[0]}"
    frac["news"] = 0.0
    notes["news"] = news_info["text"] + " (a gate, not scored, so scores stay comparable with the backtests)"

    components = [{"key": k, "label": LABELS[k], "max": w[k], "points": round(frac[k] * w[k], 1),
                   "note": notes[k]} for k in LABELS]
    score = round(sum(c["points"] for c in components), 1)
    g = s["grades"]
    grade = "A+" if score >= g["A+"] else "A" if score >= g["A"] else "B (caution)" if score >= g["B"] else "NO TRADE"

    # ---- Hard rules ----
    if rr < 1.5:
        blockers.append("No real target level ahead of price (it is already beyond the known highs/lows), so risk-to-reward cannot be measured" if not real else f"Risk-to-reward only {rr:.2f}R")
    if htf_count < 2:
        blockers.append("Fewer than 2 higher timeframes agree")

    # ---- Final decision ----
    conf_pts = next(c["points"] for c in components if c["key"] == "confirmation")
    if blockers or grade == "NO TRADE":
        decision = "NO TRADE"
    elif not in_zone or conf_pts < 0.5 * w["confirmation"]:
        decision = "WAIT FOR CONFIRMATION"
    else:
        decision = f"{direction} SETUP"

    # ---- Risk ----
    acc = mt5.account_info()
    balance = s.get("balance_override") or acc.balance
    ps = position_size(symbol, entry, stop, balance, s["risk_percent"])
    plan = {"direction": direction, "entry": entry, "zone": zone, "in_zone": in_zone, "stop": stop,
            "targets": targets, "rr": rr, "balance": balance, "risk_percent": s["risk_percent"],
            "size": ps, "profits": []}
    if ps and ps["ok"]:
        plan["profits"] = [value_of_move(symbol, abs(t[1] - entry), ps["lots"]) for t in targets]

    result.update({"decision": decision, "blockers": blockers, "components": components,
                   "score": score, "grade": grade, "plan": plan,
                   "state": final_state(decision, direction, score, blockers, plan, data_errors), "data_errors": data_errors,
                   "invalid": f"a close beyond {stop:.{info.digits}f}, or H1 structure flipping to "
                              f"{'bullish' if direction == 'SELL' else 'bearish'}"})
    return result




