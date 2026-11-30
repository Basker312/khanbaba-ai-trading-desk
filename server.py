"""Local dashboard server. Read-only analysis. No trading endpoints exist."""
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import MetaTrader5 as mt5
from flask import Flask, Response, request
from werkzeug.exceptions import HTTPException

from app.core.mt5_data import connect, load_watchlist, get_price, get_candles, WATCHLIST_FILE
from app.analysis.analyze import analyze_symbol, load_settings
from app.analysis.sessions import get_report

ROOT = Path(__file__).resolve().parent
import logging
logging.getLogger('werkzeug').setLevel(logging.ERROR)
app = Flask(__name__)
LOCK = threading.Lock()      # MT5 calls are done one at a time
WL_LOCK = threading.Lock()   # watchlist file edits
SYMBOL_RE = re.compile(r"^[A-Z0-9._#-]{2,24}$")
CATEGORIES = ("forex", "metal", "commodity", "crypto", "index")
scan_cache = {"time": None, "rows": [], "running": False, "done": 0, "total": 0}


def clean(o):
    """Make analysis results JSON-safe. Naive datetimes in this app are UTC."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, datetime):
        s = o.isoformat()
        return s + "Z" if o.tzinfo is None else s
    if isinstance(o, np.generic):
        return clean(o.item())
    if isinstance(o, float) and (o != o or o in (float("inf"), float("-inf"))):
        return None
    return o


def jsonify(data, status=200):
    return Response(json.dumps(clean(data)), status=status, mimetype="application/json")


def guess_category(sym):
    if sym.startswith(("BTC", "ETH", "LTC", "XRP", "SOL", "DOGE", "ADA")):
        return "crypto"
    if sym.startswith(("XAU", "XAG", "XPT", "XPD")):
        return "metal"
    if sym.startswith(("XCU", "XNG", "XTI", "XBR", "USOIL", "UKOIL")):
        return "commodity"
    if sym in ("US30", "US500", "USTEC", "NAS100", "DE30", "UK100", "JP225"):
        return "index"
    return "forex"


def has_header():
    return request.headers.get("X-Khanbaba") == "1"


@app.errorhandler(Exception)
def on_error(e):
    if isinstance(e, HTTPException):
        return e
    return jsonify({"error": str(e)}, 500)


@app.route("/classic")
def index():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8-sig")
    return Response(html, mimetype="text/html")


@app.route("/api/watchlist")
def api_watchlist():
    rows = []
    with LOCK:
        connect()
        for item in load_watchlist():
            sym = item["name"]
            row = {"symbol": sym, "category": item["category"], "bid": None, "ask": None,
                   "change_pct": None, "tick_time": None, "digits": 5}
            info = mt5.symbol_info(sym)
            q = get_price(sym, retries=2) if info else None
            if q and info:
                row.update(bid=q["bid"], ask=q["ask"], tick_time=q["time"], digits=info.digits)
                try:
                    d1 = get_candles(sym, "D1", 5)
                    prev_close = float(d1["close"].iloc[-2])
                    row["change_pct"] = (q["bid"] - prev_close) / prev_close * 100
                except Exception:
                    pass
            rows.append(row)
    return jsonify({"rows": rows})


@app.route("/api/watchlist/add", methods=["POST"])
def api_add():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    body = request.get_json(silent=True) or {}
    sym = str(body.get("name", "")).upper().strip()
    if not SYMBOL_RE.match(sym):
        return jsonify({"error": "Invalid symbol name"}, 400)
    cat = body.get("category")
    if cat not in CATEGORIES:
        cat = guess_category(sym)
    with LOCK:
        connect()
        if mt5.symbol_info(sym) is None:
            return jsonify({"error": f"{sym} was not found at your broker"}, 404)
    with WL_LOCK:
        data = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8-sig"))
        lst = data["watchlists"]["Main"]
        if not any(i["name"] == sym for i in lst):
            lst.append({"name": sym, "category": cat})
            WATCHLIST_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return jsonify({"ok": True})


@app.route("/api/watchlist/remove", methods=["POST"])
def api_remove():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    body = request.get_json(silent=True) or {}
    sym = str(body.get("name", "")).upper().strip()
    with WL_LOCK:
        data = json.loads(WATCHLIST_FILE.read_text(encoding="utf-8-sig"))
        lst = data["watchlists"]["Main"]
        data["watchlists"]["Main"] = [i for i in lst if i["name"] != sym]
        WATCHLIST_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return jsonify({"ok": True})


@app.route("/api/sessions")
def api_sessions():
    r = get_report()

    def win(s):
        return {"active": s["active"], "start": s["start"], "end": s["end"]}

    sess = {name: win(s) for name, s in r["sessions"].items()}
    sess["Overlap"] = win(r["overlap"])
    fx = {"open": r["forex"]["open"], "text": r["forex"]["text"], "reopen": r["forex"].get("reopen")}
    return jsonify({"now": r["now"], "sessions": sess, "forex": fx})


@app.route("/api/analyze/<symbol>")
def api_analyze(symbol):
    symbol = symbol.upper().strip()
    if not SYMBOL_RE.match(symbol):
        return jsonify({"error": "Invalid symbol name"}, 400)
    cat = next((i["category"] for i in load_watchlist() if i["name"] == symbol), guess_category(symbol))
    with LOCK:
        connect()
        r = analyze_symbol(symbol, cat)
    try:
        radar_store(symbol, r)
    except Exception:
        pass
    return jsonify(r)


def run_scan():
    try:
        items = load_watchlist()
        settings = load_settings()
        scan_cache.update(running=True, done=0, total=len(items), rows=[])
        rows = []
        for item in items:
            sym = item["name"]
            try:
                with LOCK:
                    connect()
                    r = analyze_symbol(sym, item["category"], settings)
                rows.append({"symbol": sym, "direction": r["direction"], "score": r["score"],
                             "grade": r["grade"], "decision": r.get("state", r["decision"]),
                             "why": r["blockers"][0] if r["blockers"] else ""})
            except Exception as e:
                rows.append({"symbol": sym, "direction": None, "score": None, "grade": "-",
                             "decision": "error", "why": str(e)})
            scan_cache["done"] += 1
        rows.sort(key=lambda x: x["score"] if x["score"] is not None else -1, reverse=True)
        scan_cache.update(rows=rows, time=datetime.now(timezone.utc))
    finally:
        scan_cache["running"] = False


@app.route("/api/scan/start", methods=["POST"])
def api_scan_start():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    if scan_cache["running"]:
        return jsonify({"started": False})
    scan_cache["running"] = True
    threading.Thread(target=run_scan, daemon=True).start()
    return jsonify({"started": True})


@app.route("/api/scan")
def api_scan():
    return jsonify(scan_cache)


@app.route("/api/candles/<symbol>/<tf>")
def api_candles(symbol, tf):
    from app.core.mt5_data import TIMEFRAMES
    from app.analysis.indicators import ema
    symbol = symbol.upper().strip()
    if not SYMBOL_RE.match(symbol) or tf not in TIMEFRAMES:
        return jsonify({"error": "bad request"}, 400)
    with LOCK:
        connect()
        info = mt5.symbol_info(symbol)
        if info is None:
            return jsonify({"error": symbol + " not found at your broker"}, 404)
        df = get_candles(symbol, tf, 500)
    epoch = (df["time"] - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)
    t = [int(x) for x in epoch]
    out = {"symbol": symbol, "tf": tf, "digits": info.digits}
    out["candles"] = [
        {"time": a, "open": float(o), "high": float(h), "low": float(l), "close": float(c)}
        for a, o, h, l, c in zip(t, df["open"], df["high"], df["low"], df["close"])
    ]
    for n in (20, 50, 200):
        e = ema(df["close"], n)
        out["ema" + str(n)] = [{"time": a, "value": float(v)} for a, v in zip(t, e)]
    from app.analysis.indicators import rsi as _rsi, vwap_session as _vw
    pts = lambda series: [{"time": a, "value": float(v)} for a, v in zip(t, series) if np.isfinite(v)]
    out["rsi"] = pts(_rsi(df["close"]))
    out["vwap"] = pts(_vw(df))
    vols = df["tick_volume"].astype(float).to_numpy()
    out["volume"] = [{"time": a, "value": float(v), "up": bool(c >= o)} for a, v, c, o in zip(t, vols, df["close"], df["open"])]
    return jsonify(out)


@app.route("/chart.js")
def chart_js():
    js = (ROOT / "web" / "chart.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


from app.core import journal as jr

app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024


@app.route("/journal.js")
def journal_js():
    js = (ROOT / "web" / "journal.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/journal")
def api_journal():
    return jsonify({"trades": jr.list_trades(), "stats": jr.stats()})


@app.route("/api/journal/add", methods=["POST"])
def api_journal_add():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    try:
        tid = jr.add_trade(request.get_json(silent=True) or {})
    except ValueError as e:
        return jsonify({"error": str(e)}, 400)
    return jsonify({"ok": True, "id": tid})


@app.route("/api/journal/close", methods=["POST"])
def api_journal_close():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    b = request.get_json(silent=True) or {}
    try:
        r = jr.close_trade(int(b.get("id", 0)), b.get("exit_price"), b.get("notes", ""),
                           b.get("mistakes", ""), b.get("emotion", ""))
    except (ValueError, TypeError) as e:
        return jsonify({"error": str(e)}, 400)
    return jsonify({"ok": True, "result_r": r})


@app.route("/api/journal/delete", methods=["POST"])
def api_journal_delete():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    b = request.get_json(silent=True) or {}
    try:
        jr.delete_trade(int(b.get("id", 0)))
    except (ValueError, TypeError):
        return jsonify({"error": "bad id"}, 400)
    return jsonify({"ok": True})


@app.route("/api/journal/shot/<int:tid>", methods=["POST"])
def api_journal_shot_post(tid):
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    data = request.get_data()
    if not data or len(data) > 5 * 1024 * 1024:
        return jsonify({"error": "Image is empty or larger than 5 MB"}, 400)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        ext = "png"
    elif data.startswith(b"\xff\xd8\xff"):
        ext = "jpg"
    else:
        return jsonify({"error": "Only PNG or JPG images are accepted"}, 400)
    if not jr.trade_exists(tid):
        return jsonify({"error": "Trade not found"}, 404)
    jr.SHOTS.mkdir(parents=True, exist_ok=True)
    (jr.SHOTS / f"{tid}.{ext}").write_bytes(data)
    jr.set_screenshot(tid, f"{tid}.{ext}")
    return jsonify({"ok": True})


@app.route("/api/journal/shot/<int:tid>")
def api_journal_shot_get(tid):
    from flask import send_file
    for ext, mt in (("png", "image/png"), ("jpg", "image/jpeg")):
        p = jr.SHOTS / f"{tid}.{ext}"
        if p.exists():
            return send_file(str(p), mimetype=mt)
    return jsonify({"error": "no screenshot"}, 404)


@app.route("/ticket.js")
def ticket_js():
    js = (ROOT / "web" / "ticket.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


import time as _time

_sym_cache = {"t": 0.0, "data": None}
_prev_close = {}
_selected = set()


def ensure_mt5():
    if mt5.terminal_info() is None:
        connect()


@app.route("/live.js")
def live_js():
    js = (ROOT / "web" / "live.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/symbols")
def api_symbols():
    now = _time.time()
    if _sym_cache["data"] is None or now - _sym_cache["t"] > 600:
        with LOCK:
            ensure_mt5()
            out = []
            for s in (mt5.symbols_get() or []):
                if s.trade_mode == mt5.SYMBOL_TRADE_MODE_DISABLED:
                    continue
                path = (s.path or "").replace("/", "\\")
                group = path.rsplit("\\", 1)[0] if "\\" in path else "Other"
                out.append({"name": s.name, "group": group or "Other", "desc": s.description or ""})
        out.sort(key=lambda x: (x["group"], x["name"]))
        _sym_cache["data"] = out
        _sym_cache["t"] = now
    wl = [i["name"] for i in load_watchlist()]
    return jsonify({"symbols": _sym_cache["data"], "watchlist": wl})


@app.route("/api/ticks")
def api_ticks():
    names = [n for n in request.args.get("symbols", "").upper().split(",") if SYMBOL_RE.match(n)][:40]
    if not LOCK.acquire(timeout=1.5):
        return jsonify({"busy": True, "ticks": {}})
    try:
        ensure_mt5()
        ti = mt5.terminal_info()
        connected = bool(ti and ti.connected)
        out, now = {}, _time.time()
        for n in names:
            if n not in _selected:
                mt5.symbol_select(n, True)
                _selected.add(n)
            info = mt5.symbol_info(n)
            t = mt5.symbol_info_tick(n)
            if info is None or t is None or t.time == 0:
                continue
            pc = _prev_close.get(n)
            if pc is None or now - pc[1] > 3600:
                r = mt5.copy_rates_from_pos(n, mt5.TIMEFRAME_D1, 0, 8)
                if r is not None and len(r) >= 2:
                    from app.core.dailyfix import merge_sundays
                    import pandas as _pd
                    _d = _pd.DataFrame(r)
                    _d["time"] = _pd.to_datetime(_d["time"], unit="s")
                    _d = merge_sundays(_d)
                    pc = (float(_d["close"].iloc[-2]) if len(_d) >= 2 else float(r[0]["close"]), now)
                    _prev_close[n] = pc
            ch = ((t.bid - pc[0]) / pc[0] * 100) if pc else None
            out[n] = {"bid": t.bid, "ask": t.ask, "digits": info.digits,
                      "age_s": max(0.0, now - t.time_msc / 1000.0), "change_pct": ch}
        return jsonify({"ticks": out, "connected": connected})
    finally:
        LOCK.release()


@app.route("/api/live/<symbol>/<tf>")
def api_live(symbol, tf):
    from app.core.mt5_data import TIMEFRAMES
    symbol = symbol.upper().strip()
    if not SYMBOL_RE.match(symbol) or tf not in TIMEFRAMES:
        return jsonify({"error": "bad request"}, 400)
    if not LOCK.acquire(timeout=1.5):
        return jsonify({"busy": True})
    try:
        ensure_mt5()
        info = mt5.symbol_info(symbol)
        if info is None:
            return jsonify({"error": symbol + " not found at your broker"}, 404)
        if symbol not in _selected:
            mt5.symbol_select(symbol, True)
            _selected.add(symbol)
        rates = mt5.copy_rates_from_pos(symbol, TIMEFRAMES[tf], 0, 2)
        tick = mt5.symbol_info_tick(symbol)
    finally:
        LOCK.release()
    if rates is None or len(rates) == 0 or tick is None:
        return jsonify({"busy": True})
    candles = [{"time": int(r["time"]), "open": float(r["open"]), "high": float(r["high"]),
                "low": float(r["low"]), "close": float(r["close"]), "volume": float(r["tick_volume"])} for r in rates]
    return jsonify({"symbol": symbol, "tf": tf, "digits": info.digits, "candles": candles,
                    "bid": tick.bid, "ask": tick.ask})


@app.route("/simple.js")
def simple_js():
    js = (ROOT / "web" / "simple.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/theme.js")
def theme_js():
    js = (ROOT / "web" / "theme.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/session-config")
def api_session_config():
    return Response((ROOT / "config" / "sessions.json").read_text(encoding="utf-8-sig"), mimetype="application/json")


@app.route("/api/bot")
def api_bot():
    from app.core import botdb
    if not (ROOT / "config" / "telegram.json").exists():
        return jsonify({"configured": False})
    st = botdb.read_status() or {}
    age, running = None, False
    if st.get("time"):
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(st["time"])).total_seconds()
        running = age < 40
    return jsonify({"configured": True, "running": running, "heartbeat_age_s": age,
                    "last_scan": st.get("last_scan"), "telegram": st.get("telegram", "-"),
                    "alerts_today": botdb.count_today(), "signals": botdb.recent(8)})


@app.route("/trend.js")
def trend_js():
    js = (ROOT / "web" / "trend.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


_trend_state = {"running": False}


def run_trend_update():
    if _trend_state["running"]:
        return False
    _trend_state["running"] = True
    try:
        from app.core import trendfeed
        trendfeed.update_all(lock=LOCK, ensure=ensure_mt5)
    except Exception as e:
        print("trend feed error:", type(e).__name__, str(e)[:120])
    finally:
        _trend_state["running"] = False
    return True


def trend_loop():
    _time.sleep(8)
    while True:
        run_trend_update()
        _time.sleep(900)


def start_trend_thread():
    threading.Thread(target=trend_loop, daemon=True).start()


@app.route("/api/trend")
def api_trend():
    from app.core import trenddb
    st = trenddb.read_status() or {}
    return jsonify({"start_date": st.get("start_date") or trenddb.get_start(create=False),
                    "last_update": st.get("time"), "errors": st.get("errors", []), "markets": st.get("markets", []),
                    "trades": trenddb.list_trades(200), "stats": trenddb.stats(), "updating": _trend_state["running"]})


@app.route("/api/trend/update", methods=["POST"])
def api_trend_update():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    if _trend_state["running"]:
        return jsonify({"started": False})
    threading.Thread(target=run_trend_update, daemon=True).start()
    return jsonify({"started": True})


@app.route("/easy.js")
def easy_js():
    js = (ROOT / "web" / "easy.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/alerts.js")
def alerts_js():
    js = (ROOT / "web" / "alerts.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/alerts")
def api_alerts():
    from app.core import alertsdb
    return jsonify({"alerts": alertsdb.list_alerts()})


@app.route("/api/alerts/add", methods=["POST"])
def api_alert_add():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    from app.core import alertsdb
    b = request.get_json(silent=True) or {}
    sym = str(b.get("symbol", "")).upper().strip()
    if not SYMBOL_RE.match(sym):
        return jsonify({"error": "Invalid symbol"}, 400)
    if not LOCK.acquire(timeout=3):
        return jsonify({"error": "MT5 is busy for a moment. Try again in a few seconds."}, 503)
    try:
        ensure_mt5()
        if mt5.symbol_info(sym) is None:
            return jsonify({"error": sym + " was not found at your broker"}, 404)
        mt5.symbol_select(sym, True)
        t = mt5.symbol_info_tick(sym)
    finally:
        LOCK.release()
    if t is None or t.time == 0:
        return jsonify({"error": "No price for " + sym + " yet"}, 400)
    try:
        aid, op = alertsdb.add_alert(sym, b.get("price"), b.get("note", ""), t.bid)
    except ValueError as e:
        return jsonify({"error": str(e)}, 400)
    return jsonify({"ok": True, "id": aid, "op": op})


@app.route("/api/alerts/cancel", methods=["POST"])
def api_alert_cancel():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    from app.core import alertsdb
    b = request.get_json(silent=True) or {}
    try:
        ok = alertsdb.cancel(int(b.get("id", 0)))
    except (ValueError, TypeError):
        return jsonify({"error": "bad id"}, 400)
    return jsonify({"ok": ok})


def alert_loop():
    from app.core import alertsdb
    _time.sleep(6)
    while True:
        try:
            act = alertsdb.active()
            if act:
                bids = {}
                if LOCK.acquire(timeout=2):
                    try:
                        ensure_mt5()
                        for s in sorted({a["symbol"] for a in act}):
                            mt5.symbol_select(s, True)
                            t = mt5.symbol_info_tick(s)
                            if t is not None and t.time != 0:
                                bids[s] = t.bid
                    finally:
                        LOCK.release()
                alertsdb.check(bids)
        except Exception as e:
            print("alert check error:", type(e).__name__, str(e)[:120])
        _time.sleep(4)


def start_alert_thread():
    threading.Thread(target=alert_loop, daemon=True).start()


@app.route("/fix1.js")
def fix1_js():
    js = (ROOT / "web" / "fix1.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


from app.analysis import radar as rd
from app.analysis.sessions import forex_status

RADAR = {"res": {}, "sum": {}, "t": {}, "err": {}, "events": []}
RADAR_LOCK = threading.Lock()
RADAR_CFG = {"enabled": True, "near_s": 90, "watch_s": 240, "far_s": 600, "closed_s": 1800}
_focus = {"sym": None, "t": 0.0}


def load_radar_cfg():
    try:
        d = json.loads((ROOT / "config" / "radar.json").read_text(encoding="utf-8-sig"))
        for k in RADAR_CFG:
            if k in d:
                RADAR_CFG[k] = d[k]
    except Exception:
        pass


def radar_store(sym, r):
    s = rd.classify(r)
    with RADAR_LOCK:
        RADAR["t"][sym] = _time.time()
        RADAR["err"].pop(sym, None)
        RADAR["res"][sym] = r
        old = RADAR["sum"].get(sym, {}).get("tier")
        RADAR["sum"][sym] = s
        if s["tier"] in ("READY", "NEAR") and s["tier"] != old:
            RADAR["events"].insert(0, {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                       "symbol": sym, "direction": s["direction"], "tier": s["tier"], "score": s["score"]})
            del RADAR["events"][50:]


def radar_one(sym, cat):
    if not LOCK.acquire(timeout=20):
        return
    r, err = None, None
    try:
        connect()
        r = analyze_symbol(sym, cat)
    except Exception as e:
        err = str(e)[:120]
    finally:
        LOCK.release()
    if r is None:
        with RADAR_LOCK:
            RADAR["t"][sym] = _time.time()
            RADAR["err"][sym] = err
        return
    radar_store(sym, r)


def radar_loop():
    load_radar_cfg()
    _time.sleep(12)
    while True:
        try:
            if not RADAR_CFG["enabled"]:
                _time.sleep(10)
                continue
            cats = {i["name"]: i["category"] for i in load_watchlist()}
            focus = _focus["sym"] if _time.time() - _focus["t"] < 300 else None
            if focus and focus not in cats:
                cats[focus] = guess_category(focus)
            from app.analysis import markethours
            now_u = datetime.now(timezone.utc)
            closed = {n for n, c in cats.items() if not markethours.status(c, now_u)["open"]}
            with RADAR_LOCK:
                last = dict(RADAR["t"])
                tier = {k: v.get("tier") for k, v in RADAR["sum"].items()}
            iv = {"near": RADAR_CFG["near_s"], "watch": RADAR_CFG["watch_s"], "far": RADAR_CFG["far_s"], "closed": RADAR_CFG["closed_s"]}
            sym = rd.pick_next(_time.time(), list(cats), last, tier, iv, closed, focus)
            if sym is None:
                _time.sleep(3)
                continue
            radar_one(sym, cats[sym])
            _time.sleep(2)
        except Exception as e:
            print("radar error:", type(e).__name__, str(e)[:120])
            _time.sleep(10)


def start_radar_thread():
    threading.Thread(target=radar_loop, daemon=True).start()


@app.route("/radar.js")
def radar_js():
    js = (ROOT / "web" / "radar.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/radar")
def api_radar():
    f = request.args.get("focus", "").upper().strip()
    if f and SYMBOL_RE.match(f):
        _focus["sym"], _focus["t"] = f, _time.time()
    else:
        f = ""
    try:
        since = float(request.args.get("since", "1e12"))
    except ValueError:
        since = 1e12
    names = load_watchlist()
    with RADAR_LOCK:
        rows = [{"symbol": i["name"], "category": i["category"], "summary": RADAR["sum"].get(i["name"]),
                 "analyzed": RADAR["t"].get(i["name"]), "error": RADAR["err"].get(i["name"])} for i in names]
        if f and f not in [i["name"] for i in names] and f in RADAR["sum"]:
            rows.append({"symbol": f, "category": "other", "summary": RADAR["sum"].get(f), "analyzed": RADAR["t"].get(f), "error": None})
        focus = RADAR["res"].get(f) if f and RADAR["t"].get(f, 0) > since else None
        events = list(RADAR["events"])
    return jsonify({"enabled": RADAR_CFG["enabled"], "now": _time.time(), "rows": rows, "events": events, "focus": focus})


@app.route("/fix2.js")
def fix2_js():
    js = (ROOT / "web" / "fix2.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/market/<symbol>")
def api_market(symbol):
    from app.analysis import markethours
    symbol = symbol.upper().strip()
    if not SYMBOL_RE.match(symbol):
        return jsonify({"error": "bad request"}, 400)
    cat = next((i["category"] for i in load_watchlist() if i["name"] == symbol), guess_category(symbol))
    m = markethours.status(cat, datetime.now(timezone.utc))
    return jsonify({"symbol": symbol, "category": cat, "open": m["open"], "text": m["text"], "reopen": m["reopen"]})


@app.route("/fund.js")
def fund_js():
    js = (ROOT / "web" / "fund.js").read_text(encoding="utf-8-sig")
    return Response(js, mimetype="application/javascript")


@app.route("/api/news")
def api_news():
    from app.core import newsfeed
    symbol = request.args.get("symbol", "").upper().strip()
    if symbol and not SYMBOL_RE.match(symbol):
        return jsonify({"error": "bad request"}, 400)
    cat = "forex"
    if symbol:
        cat = next((i["category"] for i in load_watchlist() if i["name"] == symbol), guess_category(symbol))
    return jsonify(newsfeed.panel_data(symbol, cat))


@app.route("/api/news/refresh", methods=["POST"])
def api_news_refresh():
    if not has_header():
        return jsonify({"error": "forbidden"}, 403)
    from app.core import newsfeed
    threading.Thread(target=newsfeed.refresh_all, daemon=True).start()
    return jsonify({"started": True})


def news_loop():
    from app.core import newsfeed
    newsfeed.load_cache()
    _time.sleep(5)
    while True:
        try:
            newsfeed.refresh_due()
        except Exception as e:
            print("news feed error:", type(e).__name__, str(e)[:120])
        _time.sleep(60)


def start_news_thread():
    threading.Thread(target=news_loop, daemon=True).start()


def _no_cache(resp):
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/")
@app.route("/desk")
def desk_page():
    return _no_cache(Response((ROOT / "web" / "desk.html").read_text(encoding="utf-8-sig"), mimetype="text/html"))


@app.route("/deskfiles/<name>")
def desk_files(name):
    types = {"desk.css": "text/css", "desk_core.js": "application/javascript",
             "desk_chart.js": "application/javascript", "desk_ui.js": "application/javascript",
             "desk_zones.js": "application/javascript", "desk_tabs.js": "application/javascript", "desk_assist.js": "application/javascript"}
    if name not in types:
        return jsonify({"error": "not found"}, 404)
    return _no_cache(Response((ROOT / "web" / name).read_text(encoding="utf-8-sig"), mimetype=types[name]))


@app.route("/api/status")
def api_status():
    out = {"mt5": {"connected": False, "server": None, "demo": None, "currency": None},
           "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if not LOCK.acquire(timeout=1.5):
        out["busy"] = True
        return jsonify(out)
    try:
        ensure_mt5()
        ti = mt5.terminal_info()
        ai = mt5.account_info()
        out["mt5"]["connected"] = bool(ti and ti.connected)
        if ai:
            out["mt5"].update(server=ai.server, demo=(ai.trade_mode == mt5.ACCOUNT_TRADE_MODE_DEMO), currency=ai.currency)
    except Exception as e:
        out["mt5"]["error"] = str(e)[:100]
    finally:
        LOCK.release()
    return jsonify(out)


@app.route("/api/zones/<symbol>/<tf>")
def api_zones(symbol, tf):
    from app.analysis.levels import closed_only
    from app.analysis.zones import compute_zones
    symbol = symbol.upper().strip()
    if not SYMBOL_RE.match(symbol) or tf not in ("M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"):
        return jsonify({"error": "bad request"}, 400)
    with LOCK:
        ensure_mt5()
        info = mt5.symbol_info(symbol)
        if info is None:
            return jsonify({"error": symbol + " not found at your broker"}, 404)
        df = get_candles(symbol, tf, 400)
        tick = mt5.symbol_info_tick(symbol)
    last_tick = pd.to_datetime(tick.time, unit="s") if tick is not None and tick.time else None
    df = closed_only(df, tf, last_tick, datetime.now(timezone.utc).replace(tzinfo=None))
    out = compute_zones(df)
    out.update(symbol=symbol, tf=tf, digits=info.digits)
    return jsonify(out)


@app.route("/api/bias")
def api_bias():
    rows = []
    with RADAR_LOCK:
        for i in load_watchlist():
            r = RADAR["res"].get(i["name"]) or {}
            st = r.get("struct") or {}
            rows.append({"symbol": i["name"], "category": i["category"], "W1": (st.get("W1") or {}).get("bias"),
                         "D1": (st.get("D1") or {}).get("bias"), "H4": (st.get("H4") or {}).get("bias"),
                         "H1": (st.get("H1") or {}).get("bias"), "analyzed": RADAR["t"].get(i["name"])})
    return jsonify({"rows": rows, "now": _time.time()})


@app.route("/api/calendar")
def api_calendar():
    from app.core import newsfeed
    try:
        hours = max(1, min(168, int(request.args.get("hours", "24"))))
    except ValueError:
        hours = 24
    return jsonify(newsfeed.upcoming_events(hours=hours))


if __name__ == "__main__":
    print("Dashboard running at http://127.0.0.1:8000   (press Ctrl+C to stop)")
    start_trend_thread()
    start_alert_thread()
    start_radar_thread()
    start_news_thread()
    app.run(host="127.0.0.1", port=8000, threaded=True)

