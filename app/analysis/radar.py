"""Radar: turns an analysis result into a tier with where/when facts, and decides which market to check next.
Pure functions, no MT5. Analysis only."""

NAMES = {"structure": "H1 structure", "htf": "higher timeframes", "liquidity": "liquidity and targets",
         "entry": "entry zone", "confirmation": "M15/M5 confirmation", "session": "session",
         "rr": "risk-to-reward", "news": "news"}


def _iso(x):
    if x is None:
        return None
    return x.isoformat() if hasattr(x, "isoformat") else str(x)


def classify(r):
    dec = str(r.get("decision", ""))
    plan = r.get("plan")
    score = r.get("score")
    blockers = r.get("blockers") or []
    direction = r.get("direction")
    comps = r.get("components") or []
    tier = "IDLE"
    if plan and direction:
        if dec.endswith("SETUP"):
            tier = "READY"
        elif dec.startswith("WAIT"):
            tier = "NEAR"
        elif dec == "NO TRADE" and not blockers and score is not None and score >= 60:
            tier = "WATCH"
    if r.get("state") in ("READY", "NEAR", "WATCH"):
        tier = r["state"]
    elif r.get("state") in ("NO TRADE", "DATA ERROR"):
        tier = "IDLE"
    out = {"symbol": r.get("symbol"), "tier": tier, "direction": direction, "decision": dec,
           "grade": r.get("grade"), "score": score, "digits": r.get("digits", 5), "price": r.get("price"),
           "analyzed_at": _iso(r.get("now")), "atr_h1": (r.get("atrs") or {}).get("H1"),
           "need": [], "plan": None, "idle_reason": ""}
    if tier == "IDLE" and r.get("data_errors"):
        out["idle_reason"] = "DATA ERROR: " + str(r["data_errors"][0])
        return out
    if tier == "IDLE":
        if not direction:
            out["idle_reason"] = "Daily and 4H disagree on a direction"
        elif blockers:
            out["idle_reason"] = str(blockers[0])
        elif score is not None:
            out["idle_reason"] = "score %s is below 60" % score
        return out

    entry, stop = float(plan["entry"]), float(plan["stop"])
    risk = abs(entry - stop) or 1e-9
    z = plan.get("zone")
    out["plan"] = {
        "entry": entry, "stop": stop, "in_zone": bool(plan.get("in_zone")), "rr": plan.get("rr"),
        "zone": ({"tf": z["tf"], "bottom": float(z["bottom"]), "top": float(z["top"])} if z else None),
        "targets": [{"name": str(t[0]), "level": float(t[1]), "r": abs(float(t[1]) - entry) / risk,
                     "estimate": "estimate" in str(t[0])} for t in plan.get("targets", [])]}

    need = []
    if tier != "READY":
        if z and not plan.get("in_zone"):
            need.append("price to reach the entry zone")
        if not z:
            need.append("an entry zone near price")
        conf = next((c for c in comps if c.get("key") == "confirmation"), None)
        if conf and conf.get("max") and conf["points"] < 0.5 * conf["max"]:
            need.append("M15 and M5 to confirm")
        if tier == "WATCH":
            weak = sorted((c for c in comps if c.get("key") != "news" and c.get("max")),
                          key=lambda c: c["points"] / c["max"])[:2]
            need.append("a higher score (now %s, needs 70); weakest: %s" % (
                score, " and ".join(NAMES.get(c["key"], c["key"]) for c in weak)))
    out["need"] = need
    return out


def pick_next(now, names, last, tier, intervals, closed=(), focus=None):
    """Which symbol is most overdue for a check? Returns None when nothing is due."""
    best, best_ratio = None, 1.0
    for s in names:
        if s in closed:
            iv = intervals["closed"]
        elif focus is not None and s == focus:
            iv = intervals["near"]
        else:
            t = tier.get(s)
            iv = intervals["near"] if t in ("READY", "NEAR") else intervals["watch"] if t == "WATCH" else intervals["far"]
        ratio = (now - last.get(s, 0.0)) / float(iv)
        if ratio >= best_ratio:
            best, best_ratio = s, ratio
    return best
