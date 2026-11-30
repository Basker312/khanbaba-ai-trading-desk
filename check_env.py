"""Environment inspection. Read-only. Writes ENVIRONMENT_REPORT.md. No passwords, no trading."""
import importlib.metadata as md
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

lines = [f"# Environment Report", f"Generated: {datetime.now():%Y-%m-%d %H:%M} (local time)", ""]
issues = []


def sec(title):
    lines.extend(["", f"## {title}"])


sec("System")
lines.append(f"- Windows: {platform.platform()}")
lines.append(f"- Python: {sys.version.split()[0]} ({sys.executable})")
if sys.version_info >= (3, 13):
    issues.append("Python 3.13+ is very new; some libraries may lack ready-made installers.")
git = shutil.which("git")
if git:
    out = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
    lines.append(f"- Git: {out}")
else:
    lines.append("- Git: NOT installed (optional)")
total, used, free = shutil.disk_usage("C:\\")
lines.append(f"- Disk C: free {free / 1e9:.1f} GB of {total / 1e9:.1f} GB")
if free < 5e9:
    issues.append("Less than 5 GB free on C:.")

sec("Installed Python packages (this environment)")
for name in ["MetaTrader5", "pandas", "numpy", "flask", "tzdata", "pytest", "streamlit",
             "plotly", "ccxt", "pillow", "anthropic"]:
    try:
        lines.append(f"- {name}: {md.version(name)}")
    except md.PackageNotFoundError:
        lines.append(f"- {name}: not installed")

sec("MetaTrader 5 (read-only inspection)")
try:
    import MetaTrader5 as mt5
    if not mt5.initialize():
        lines.append(f"- Could not connect to the MT5 terminal: {mt5.last_error()}")
        issues.append("MT5 is not reachable. Open MT5 and log in to the demo account.")
    else:
        t = mt5.terminal_info()
        a = mt5.account_info()
        lines.append(f"- Terminal: {t.name}")
        lines.append(f"- Install path: {t.path}")
        lines.append(f"- Connected to broker: {t.connected}")
        lines.append(f"- Server: {a.server}")
        lines.append(f"- Account mode: {'DEMO' if a.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO else 'NOT DEMO'}")
        lines.append(f"- Currency: {a.currency}")
        syms = mt5.symbols_get()
        lines.append(f"- Symbols available at broker: {len(syms) if syms else 0}")
        if a.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            issues.append("Account is NOT demo. Stop and switch to a demo account.")
        mt5.shutdown()
except Exception as e:
    lines.append(f"- MT5 check failed: {e}")
    issues.append("MetaTrader5 package problem.")

sec("TradingView desktop app")
cands = [Path(os.environ.get("LOCALAPPDATA", "")) / "TradingView",
         Path(os.environ.get("PROGRAMFILES", "")) / "TradingView"]
found = [str(p) for p in cands if p.exists()]
lines.append("- Desktop app folder: " + (", ".join(found) if found else "not found (the website version is fine and cannot be detected here)"))

sec("Can the new prompt's packages install on this Python? (dry run, nothing is installed)")
try:
    r = subprocess.run([sys.executable, "-m", "pip", "install", "--dry-run", "streamlit", "plotly", "ccxt", "pytest", "pillow"],
                       capture_output=True, text=True, timeout=240)
    tail = (r.stdout + r.stderr).strip().splitlines()[-4:]
    if r.returncode == 0:
        lines.append("- Result: OK, all of them can be installed.")
    else:
        lines.append("- Result: PROBLEM")
        issues.append("Some requested packages cannot be installed on this Python version.")
    lines.extend(f"    {x}" for x in tail)
except Exception as e:
    lines.append(f"- Dry run failed: {e}")

sec("Existing project")
root = Path(__file__).resolve().parent
for p in sorted(root.iterdir()):
    if p.name not in ("venv", "__pycache__"):
        lines.append(f"- {p.name}{'/' if p.is_dir() else ''}")

sec("Issues and recommendations")
lines.extend([f"- {i}" for i in issues] or ["- No blocking issues found."])
lines.append("- Trading is disabled everywhere. No order functions exist in this project.")

Path(r".\ENVIRONMENT_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
print("\nSaved: .\\ENVIRONMENT_REPORT.md")
