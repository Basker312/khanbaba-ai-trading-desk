"""Daily candles from some brokers include a short Sunday bar (the weekend session opening).
Merge it into the following Monday so one bar = one trading day.
Full 7-day markets (crypto) have full-size Sunday bars and are left alone."""
import numpy as np


def merge_sundays(df, stub_ratio=0.30):
    d = df.reset_index(drop=True).copy()
    if d.empty or "time" not in d.columns:
        return d
    wd = d["time"].dt.day_of_week.to_numpy()
    vol = d["tick_volume"].to_numpy(dtype=float) if "tick_volume" in d.columns else None
    drop = []
    for i in range(len(d) - 1):
        if wd[i] != 6 or wd[i + 1] != 0:
            continue
        if vol is not None:
            ref = [vol[k] for k in range(max(0, i - 40), i) if wd[k] < 5][-20:]
            if len(ref) >= 5 and vol[i] >= stub_ratio * float(np.median(ref)):
                continue  # a full-size Sunday bar: leave it alone
        d.at[i + 1, "open"] = d.at[i, "open"]
        d.at[i + 1, "high"] = max(d.at[i + 1, "high"], d.at[i, "high"])
        d.at[i + 1, "low"] = min(d.at[i + 1, "low"], d.at[i, "low"])
        if vol is not None:
            d.at[i + 1, "tick_volume"] = d.at[i + 1, "tick_volume"] + d.at[i, "tick_volume"]
        drop.append(i)
    return d.drop(index=drop).reset_index(drop=True)

