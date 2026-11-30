import numpy as np
import pandas as pd

from app.analysis.zones import compute_zones, order_block_candidates


def frame(rows):
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df["time"] = pd.date_range("2026-01-01", periods=len(df), freq="15min")
    df["tick_volume"] = 100
    return df


FLAT = [(100.0, 100.5, 99.5, 100.0)] * 30


def test_bullish_order_block_candidate_is_found():
    rows = FLAT + [(100.4, 100.5, 99.6, 99.8), (99.8, 103.2, 99.8, 103.0)] + [(103.0, 104.0, 102.5, 103.5)] * 6
    obs = order_block_candidates(frame(rows), 1.0)
    assert len(obs) == 1 and obs[0]["type"] == "Bullish"
    assert obs[0]["bottom"] == 99.6 and obs[0]["top"] == 100.5


def test_a_block_that_price_returned_to_is_dropped():
    rows = (FLAT + [(100.4, 100.5, 99.6, 99.8), (99.8, 103.2, 99.8, 103.0)] + [(103.0, 104.0, 102.5, 103.5)] * 3
            + [(103.0, 103.2, 100.0, 100.8)] + [(100.8, 101.5, 100.6, 101.0)] * 3)
    assert order_block_candidates(frame(rows), 1.0) == []


def test_bearish_order_block_candidate_is_found():
    rows = FLAT + [(99.6, 100.4, 99.5, 100.2), (100.2, 100.2, 96.8, 97.0)] + [(97.0, 97.5, 96.0, 96.5)] * 6
    obs = order_block_candidates(frame(rows), 1.0)
    assert len(obs) == 1 and obs[0]["type"] == "Bearish"
    assert obs[0]["bottom"] == 99.5 and obs[0]["top"] == 100.4


def test_zero_atr_gives_nothing():
    rows = FLAT + [(100.4, 100.5, 99.6, 99.8), (99.8, 103.2, 99.8, 103.0)] + [(103.0, 104.0, 102.5, 103.5)] * 6
    assert order_block_candidates(frame(rows), 0) == []


def test_compute_zones_shape_and_tiny_input():
    rng = np.random.default_rng(1)
    c = 100 + np.cumsum(rng.normal(0, 0.5, 300))
    z = compute_zones(frame([(x, x + 0.4, x - 0.4, x + 0.1) for x in c]))
    assert set(z) == {"atr", "fvg", "ob", "liquidity"} and set(z["liquidity"]) == {"high", "low"}
    assert all(set(g) == {"type", "bottom", "top", "time"} for g in z["fvg"])
    assert compute_zones(frame(FLAT[:5]))["fvg"] == []
