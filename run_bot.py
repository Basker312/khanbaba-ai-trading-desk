"""Signal bot: scans the watchlist, sends Telegram alerts, answers TAKE/SKIP.
Analysis and journal logging only. This file contains no trading functions.
Use --test to run without scanning (for trying the buttons)."""
import sys
import threading
import time
from datetime import datetime, timezone

from app.core import botdb
from app.core.mt5_data import connect, load_watchlist
from app.analysis.analyze import analyze_symbol, load_settings
from app.core.telegram_bot import Bot, load_cfg, build_text, signal_fields

stop = threading.Event()
state = {"last_scan": None, "scan_error": None, "scanned": 0, "scanning": False}


def scan_once(bot, cfg):
    settings = load_settings()
    items = load_watchlist()
    botdb.expire_old(cfg["expire_minutes"])
    state["scan_error"] = None
    state["scanning"] = True
    scanned = 0
    try:
        for item in items:
            if stop.is_set():
                return
            sym = item["name"]
            try:
                r = analyze_symbol(sym, item["category"], settings)
            except Exception as e:
                state["scan_error"] = sym + ": " + str(e)[:120]
                continue
            scanned += 1
            if not str(r["decision"]).endswith("SETUP") or not r.get("plan"):
                continue
            if (r["score"] or 0) < cfg["min_score"]:
                continue
            direction = r["plan"]["direction"]
            if botdb.recently_sent(sym, direction, cfg["cooldown_hours"]):
                continue
            if botdb.count_today() >= cfg["max_per_day"]:
                continue
            sid = botdb.add_signal(signal_fields(r))
            buttons = [[{"text": "\u2705 TAKE (log it)", "callback_data": "take:" + str(sid)},
                        {"text": "\u274C SKIP", "callback_data": "skip:" + str(sid)}]]
            ok = bot.send(build_text(sid, r, cfg), buttons)
            if not ok:
                botdb.set_status(sid, "failed")
            print(datetime.now().strftime("%H:%M"), "signal", direction, sym, "sent" if ok else "FAILED", flush=True)
    finally:
        state["scanning"] = False
    state["last_scan"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    state["scanned"] = scanned


def scanner(bot, cfg):
    while not stop.is_set():
        wait = cfg["scan_minutes"] * 60
        try:
            connect()
            scan_once(bot, cfg)
        except Exception as e:
            state["scan_error"] = str(e)[:150]
            wait = 60
        stop.wait(wait)


def poll(bot):
    offset, wait = None, 1
    while not stop.is_set():
        params = {"timeout": 25, "allowed_updates": ["message", "callback_query"]}
        if offset is not None:
            params["offset"] = offset
        res = bot.api("getUpdates", params, timeout=40)
        if not res.get("ok"):
            bot.last_error = res.get("description", "error")
            stop.wait(min(30, wait))
            wait = min(30, wait * 2)
            continue
        wait = 1
        bot.last_error = None
        for u in res.get("result", []):
            offset = u["update_id"] + 1
            try:
                bot.handle(u)
            except Exception as e:
                print("handler error:", type(e).__name__, str(e)[:100], flush=True)


def main():
    test_only = "--test" in sys.argv
    cfg = load_cfg()
    bot = Bot(cfg)
    me = bot.api("getMe")
    if not me.get("ok"):
        print("Telegram rejected the token:", me.get("description"))
        return
    bot.api("deleteWebhook")
    print("Signal bot online as @" + me["result"]["username"] + (" (TEST MODE: no scanning)" if test_only else "") + ". Press Ctrl+C to stop.", flush=True)
    bot.send("KHANBABA signal bot is online" + (" (test mode: no scanning)" if test_only else "") + ". Alerts only: you place any trade yourself in MT5.")
    threading.Thread(target=poll, args=(bot,), daemon=True).start()
    if not test_only:
        threading.Thread(target=scanner, args=(bot, cfg), daemon=True).start()
    try:
        while True:
            botdb.write_status({"running": True, "last_scan": state["last_scan"],
                                "telegram": bot.last_error or "ok",
                                "scan_error": "scanning off (test mode)" if test_only else state["scan_error"],
                                "alerts_today": botdb.count_today()})
            time.sleep(10)
    except KeyboardInterrupt:
        stop.set()
        print("Stopped.")


main()
