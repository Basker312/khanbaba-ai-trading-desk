"""Builds the release: a clean folder ready for GitHub plus a zip. Analysis only. No trading functions here."""
import hashlib
import importlib.metadata as md
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import release_docs as rd

ROOT = Path(__file__).resolve().parent
NAME = "KHANBABA-AI-TRADING-DESK"
OUT = ROOT / "dist"
STAGE = OUT / NAME
EXTRAS = ROOT / "release_extras"
BAD_WORDS = ["order" + "_send", "TRADE" + "_ACTION"]
ROOT_FILES = [
    "server.py", "release_docs.py", "build_package.py", "pytest.ini",
    "run_analysis.py", "run_scanner.py", "run_backtest.py", "run_strategies.py", "run_swing.py", "run_trend.py",
    "run_trend_feed.py", "run_bot.py", "setup_telegram.py", "test_signal.py",
    "check_env.py", "check_mt5_v2.py", "check_data.py", "check_feeds.py", "check_history.py", "check_telegram.py",
    "check_tls.py", "check_desk.py", "verify_trend.py", "market_hours.py", "market_hours2.py",
    "analyze_csv.py", "analyze_lab.py", "analyze_trend.py",
    "show_analysis.py", "show_levels.py", "show_sessions.py", "show_watchlist.py",
]
DIRS = ["app", "web", "tests"]
CONFIGS = ["watchlist.json", "settings.json", "sessions.json", "market_hours.json", "sources.json",
           "fundamentals.json", "radar.json"]
PACKAGES = ["MetaTrader5", "pandas", "numpy", "flask", "tzdata", "pytest", "truststore"]
TEXT_EXT = {".py", ".js", ".json", ".html", ".css", ".md", ".txt", ".bat", ".ini"}
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".git"}
FORBID_NAME = re.compile(r"(^|/)\.env|\.db$|\.csv$|telegram\.json$|bot_status|news_cache|trend_status|\.bak|__pycache__|\.pyc$")
TOKEN = re.compile(r"\b\d{8,11}:[A-Za-z0-9_-]{30,}\b")


BS = "\\"
HC = "C:" + BS + "khanbaba"          # the hard-coded project folder
HC2 = "C:" + BS * 2 + "khanbaba"     # the same, as written inside ordinary string literals


def portable(text):
    """Make hard-coded project paths relative, so the code runs from any folder."""
    text = text.replace(HC2 + BS * 2, "." + BS * 2)
    text = text.replace(HC + BS, "." + BS)
    return text.replace('Path(r"' + HC + '")', "Path(__file__).resolve().parent")


def put(path, text, crlf=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as fh:
        fh.write(text)


def copy_source(src, dest):
    if src.suffix.lower() in TEXT_EXT:
        text = src.read_text(encoding="utf-8-sig")
        put(dest, portable(text) if src.suffix == ".py" else text)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def maybe_license():
    if "--license-mit" not in sys.argv:
        return
    i = sys.argv.index("--license-mit")
    name = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
    if not name:
        sys.exit('Usage: python build_package.py --license-mit "Your Full Name"')
    EXTRAS.mkdir(exist_ok=True)
    p = EXTRAS / "LICENSE"
    if p.exists():
        print("release_extras\\LICENSE already exists: left unchanged")
    else:
        p.write_text(rd.mit(name, datetime.now().year), encoding="utf-8")
        print("release_extras\\LICENSE written (MIT, " + name + ")")


def clean_stage():
    STAGE.mkdir(parents=True, exist_ok=True)
    for c in STAGE.iterdir():
        if c.name == ".git":
            continue  # keep the repository history
        shutil.rmtree(c, ignore_errors=True) if c.is_dir() else c.unlink()


def stage_files():
    missing = []
    for f in ROOT_FILES:
        src = ROOT / f
        if src.exists():
            copy_source(src, STAGE / f)
        else:
            missing.append(f)
    for d in DIRS:
        for src in sorted((ROOT / d).rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(ROOT)
            if SKIP_PARTS & set(rel.parts) or src.suffix == ".pyc" or ".bak" in src.name:
                continue
            copy_source(src, STAGE / rel)
    for c in CONFIGS:
        src = ROOT / "config" / c
        if src.exists():
            copy_source(src, STAGE / "config" / c)
        else:
            missing.append("config/" + c)
    put(STAGE / "config" / "terminal.json", '{"path": ""}\n')
    return missing


def write_docs():
    date = datetime.now().strftime("%Y-%m-%d")
    shot = "![The Desk](docs/screenshots/desk.png)\n\n" if (EXTRAS / "docs" / "screenshots" / "desk.png").exists() else ""
    for rel, text in rd.DOCS.items():
        put(STAGE / rel, text.replace("{{DATE}}", date).replace("{{SCREENSHOT}}", shot))
    put(STAGE / "INSTALL.bat", rd.INSTALL_BAT, crlf=True)
    put(STAGE / "START_TRADING_DESK.bat", rd.START_BAT, crlf=True)
    put(STAGE / ".gitignore", rd.GITIGNORE)
    put(STAGE / ".gitattributes", rd.GITATTRIBUTES)
    pins = []
    for pkg in PACKAGES:
        try:
            pins.append(f"{pkg}=={md.version(pkg)}")
        except md.PackageNotFoundError:
            sys.exit(f"Package {pkg} is not installed in this environment. Activate the venv first.")
    put(STAGE / "requirements.txt", "\n".join(pins) + "\n")
    put(STAGE / "VERSION.txt", f"{NAME}\nBuilt: {date}\nPython used: {sys.version.split()[0]}\n" + "\n".join(pins) + "\n")
    if EXTRAS.exists():
        for src in sorted(EXTRAS.rglob("*")):
            if src.is_file():
                dest = STAGE / src.relative_to(EXTRAS)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)


def scan():
    problems = []
    for f in sorted(STAGE.rglob("*")):
        rel = f.relative_to(STAGE)
        if not f.is_file() or ".git" in rel.parts:
            continue
        r = rel.as_posix()
        if FORBID_NAME.search(r.lower()):
            problems.append("must not be published: " + r)
        if f.stat().st_size > 2000000:
            problems.append("file larger than 2 MB: " + r)
        if f.suffix.lower() in TEXT_EXT or f.name in (".gitignore", ".gitattributes"):
            t = f.read_text(encoding="utf-8", errors="ignore")
            if TOKEN.search(t):
                problems.append(r + ": contains something that looks like a bot token")
            if HC in t or HC2 in t:
                problems.append(r + ": still has a hard-coded project path")
            if f.suffix == ".py":
                if r != "tests/test_safety.py":
                    for w in BAD_WORDS:
                        if w in t:
                            problems.append(r + ": contains forbidden trading text")
                try:
                    compile(t, r, "exec")
                except SyntaxError as e:
                    problems.append(f"{r}: syntax error {e}")
    return problems


def run_tests():
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=str(STAGE),
                       capture_output=True, text=True)
    for p in list(STAGE.rglob("__pycache__")):
        shutil.rmtree(p, ignore_errors=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip().splitlines()[-6:]


def make_zip():
    OUT.mkdir(exist_ok=True)
    z = OUT / (NAME + ".zip")
    if z.exists():
        z.unlink()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(STAGE.rglob("*")):
            rel = f.relative_to(STAGE)
            if f.is_file() and ".git" not in rel.parts:
                zf.write(f, (Path(NAME) / rel).as_posix())
    with zipfile.ZipFile(z) as zf:
        if zf.testzip() is not None:
            sys.exit("The zip is corrupt.")
    return z


def main():
    print("Building the release ...\n")
    maybe_license()
    clean_stage()
    missing = stage_files()
    write_docs()
    problems = scan()
    if problems:
        print("BUILD FAILED. Nothing was zipped. Fix these first:")
        for p in problems:
            print("  -", p)
        sys.exit(1)
    ok, tail = run_tests()
    print("Self-test inside the clean copy:", "PASSED" if ok else "FAILED")
    print("  " + "\n  ".join(tail))
    if not ok:
        print("\nBUILD FAILED: the tests do not pass in the clean copy. Nothing was zipped.")
        sys.exit(1)
    z = make_zip()
    files = [f for f in STAGE.rglob("*") if f.is_file() and ".git" not in f.relative_to(STAGE).parts]
    tops = {}
    for f in files:
        k = f.relative_to(STAGE).parts[0] if len(f.relative_to(STAGE).parts) > 1 else "(top level)"
        tops[k] = tops.get(k, 0) + 1
    print(f"\nFiles: {len(files)} ->", ", ".join(f"{k}: {v}" for k, v in sorted(tops.items())))
    if missing:
        print("Not found and left out:", ", ".join(missing))
    print("The checks passed: no tokens, databases, data files or hard-coded paths, no order-sending text, all Python compiles.")
    print(f"\nGitHub-ready folder: {STAGE}")
    print(f"Zip: {z}  ({z.stat().st_size / 1024:.0f} KB)")
    print("SHA-256:", hashlib.sha256(z.read_bytes()).hexdigest())
    if not (EXTRAS / "LICENSE").exists():
        print('\nNo LICENSE yet. To add the MIT license: python build_package.py --license-mit "Your Full Name"')
    if not (EXTRAS / "docs" / "screenshots" / "desk.png").exists():
        print("Optional: save a screenshot as release_extras\\docs\\screenshots\\desk.png and rebuild: the README will show it.")


main()
# END OF FILE
