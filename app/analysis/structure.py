"""Simplified market structure: swing points, HH/HL/LH/LL, BOS, CHoCH."""


def find_swings(df, k=3):
    """A swing high is the highest bar among k bars on each side. Same for lows.
    The last k bars can't be confirmed yet, so they are never swings."""
    w = 2 * k + 1
    is_high = df["high"] == df["high"].rolling(w, center=True).max()
    is_low = df["low"] == df["low"].rolling(w, center=True).min()
    raw = []
    for i in range(len(df)):
        if is_high.iloc[i]:
            raw.append(["high", i, float(df["high"].iloc[i])])
        if is_low.iloc[i]:
            raw.append(["low", i, float(df["low"].iloc[i])])
    swings = []
    for kind, i, price in raw:
        if swings and swings[-1][0] == kind:
            better = price >= swings[-1][2] if kind == "high" else price <= swings[-1][2]
            if better:
                swings[-1] = [kind, i, price]
        else:
            swings.append([kind, i, price])
    return swings


def analyze_structure(df, k=3):
    swings = find_swings(df, k)
    highs = [s for s in swings if s[0] == "high"]
    lows = [s for s in swings if s[0] == "low"]
    if len(highs) < 2 or len(lows) < 2:
        return {"bias": "Unclear", "pattern": "not enough swings", "event": "None",
                "last_high": None, "last_low": None}

    h1, h2 = highs[-2][2], highs[-1][2]
    l1, l2 = lows[-2][2], lows[-1][2]
    close = float(df["close"].iloc[-1])

    if h2 > h1 and l2 > l1:
        bias, pattern = "Bullish", "HH + HL"
    elif h2 < h1 and l2 < l1:
        bias, pattern = "Bearish", "LH + LL"
    else:
        bias = "Sideways/Transitioning"
        pattern = ("HH" if h2 > h1 else "LH") + " + " + ("HL" if l2 > l1 else "LL")

    event = "None"
    if bias == "Bullish":
        if close > h2:
            event = "BOS up (bullish continuation)"
        elif close < l2:
            event = "CHoCH down (bearish warning)"
    elif bias == "Bearish":
        if close < l2:
            event = "BOS down (bearish continuation)"
        elif close > h2:
            event = "CHoCH up (bullish warning)"
    else:
        # Unclear structure, but price has closed beyond the last swing: call it.
        if close > h2:
            bias = "Bullish (breakout)"
            event = "Closed above last swing high"
        elif close < l2:
            bias = "Bearish (breakdown)"
            event = "Closed below last swing low"

    return {"bias": bias, "pattern": pattern, "event": event,
            "last_high": h2, "last_low": l2}
