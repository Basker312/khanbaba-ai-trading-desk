"""Safety guard: this project is analysis-only. No file may contain order-sending code."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN = ["order_send", "TRADE_ACTION"]
SKIP = {"venv", "tests", "__pycache__"}


def test_no_order_functions_anywhere():
    offenders = []
    for p in ROOT.rglob("*.py"):
        if SKIP & set(p.relative_to(ROOT).parts):
            continue
        text = p.read_text(encoding="utf-8-sig", errors="ignore")
        for word in FORBIDDEN:
            if word in text:
                offenders.append(f"{p.name}: {word}")
    assert not offenders, "Trading code found: " + ", ".join(offenders)
