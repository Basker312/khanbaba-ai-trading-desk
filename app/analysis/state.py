"""One decision state for the whole app. Pure function, no MT5."""

STATES = ("READY", "NEAR", "WATCH", "NO TRADE", "DATA ERROR")


def final_state(decision, direction, score, blockers, plan, data_errors):
    """READY: all conditions verified and entry confirmed. NEAR: direction and zone known, confirmation missing.
    WATCH: developing. NO TRADE: invalid, conflicting or incomplete. DATA ERROR: essential data missing or old."""
    if data_errors:
        return "DATA ERROR"
    dec = str(decision or "")
    if plan and direction:
        if dec.endswith("SETUP"):
            return "READY"
        if dec.startswith("WAIT"):
            return "NEAR"
        if dec == "NO TRADE" and not blockers and score is not None and score >= 60:
            return "WATCH"
    return "NO TRADE"
