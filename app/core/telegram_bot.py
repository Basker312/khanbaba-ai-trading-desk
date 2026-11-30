"""Telegram side of the signal bot. Alerts and journal logging only: there is no trading code here."""
import html
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.core import botdb, journal
from app.core.telegram_api import call

ROOT = Path(__file__).resolve().parents[2]
CFG_FILE = ROOT / "config" / "telegram.json"
DEFAULTS = {"scan_minutes": 10, "min_score": 70, "cooldown_hours": 4, "max_per_day": 5, "expire_minutes": 15}
DOT = "\u00b7"

HELP = ("<b>KHANBABA signal bot</b>\n"
        "A message arrives when a BUY or SELL setup qualifies. Tap TAKE to log it in your journal "
        "(you place the trade yourself in MT5) or SKIP.\n\n"
        "/open - open journal trades\n"
        "/close ID PRICE - close a trade and get its R, e.g. /close 3 3571.20\n"
        "/stats - results so far\n"
        "/signals - recent signals\n"
        "/status - bot status\n"
        "/help - this message")


def load_cfg():
    cfg = dict(DEFAULTS)
    cfg.update(json.loads(CFG_FILE.read_text(encoding="utf-8-sig")))
    if not cfg.get("token") or not cfg.get("chat_id"):
        raise RuntimeError("config/telegram.json needs a token and a chat_id. Run setup_telegram.py first.")
    cfg["chat_id"] = int(cfg["chat_id"])
    return cfg


def _tz():
    try:
        c = json.loads((ROOT / "config" / "sessions.json").read_text(encoding="utf-8-sig"))
        return ZoneInfo(c.get("display_timezone", "Asia/Karachi"))
    except Exception:
        return ZoneInfo("Asia/Karachi")


def signal_fields(r):
    p = r["plan"]
    t = [x[1] for x in p["targets"]] + [None, None, None]
    ses = [s for s in r["active_sessions"] if s in ("Asian", "London", "New York")]
    sz = p.get("size")
    return {"symbol": r["symbol"], "direction": p["direction"], "grade": r["grade"], "score": r["score"],
            "entry": p["entry"], "stop": p["stop"], "tp1": t[0], "tp2": t[1], "tp3": t[2],
            "lots": sz["lots"] if sz and sz.get("ok") else None, "risk_pct": p["risk_percent"],
            "session": "Overlap" if r["overlap"] else (ses[0] if ses else "Other"),
            "setup": "telegram signal: score %s grade %s" % (r["score"], r["grade"])}


def build_text(sid, r, cfg, test=False):
    e = html.escape
    p = r["plan"]
    d = r["digits"]
    f = lambda v: format(float(v), "." + str(d) + "f")
    dirn = p["direction"]
    risk = abs(p["entry"] - p["stop"]) or 1e-9
    z = p.get("zone")
    real = [t for t in p["targets"] if "estimate" not in str(t[0])]
    near_r = abs(real[0][1] - p["entry"]) / risk if real else 0.0
    zone_txt = (e(str(z["tf"])) + " fair value gap " + f(z["bottom"]) + " to " + f(z["top"])) if z else "the entry zone"
    why = ("D1 and H4 are both " + e(r["struct"]["D1"]["bias"]) + ", price is inside the " + zone_txt +
           ", M15 and M5 confirm, and the nearest real target pays " + format(near_r, ".2f") + "R.")
    atr = (r.get("atrs") or {}).get("M15")
    atr_txt = (" = " + format(risk / atr, ".1f") + " x M15 ATR") if atr else ""
    sz = p.get("size")
    if sz and sz.get("ok"):
        size = str(sz["lots"]) + " lots, risk $" + format(sz["risk_amount"], ".2f") + " (" + str(p["risk_percent"]) + "% of " + format(p["balance"], ".0f") + " USD)"
    elif sz:
        size = "no safe size: the budget $" + format(sz["risk_amount"], ".2f") + " is below the minimum lot's risk ($" + format(sz["risk_at_min_lot"], ".2f") + ")"
    else:
        size = "could not be calculated"
    icon = "\U0001F7E2" if dirn == "BUY" else "\U0001F534"
    lines = []
    if test:
        lines.append("<b>TEST MESSAGE: not a real setup</b>")
    lines.append(icon + " <b>" + dirn + " SETUP " + DOT + " " + e(r["symbol"]) + "</b>")
    lines.append("Grade " + e(str(r["grade"])) + " " + DOT + " score " + str(r["score"]) + "/100 " + DOT + " signal #" + str(sid) + " " + DOT + " " + datetime.now(_tz()).strftime("%H:%M") + " local")
    lines.append("")
    lines.append("<b>Why:</b> " + why)
    lines.append("")
    lines.append("<b>Entry:</b> " + f(p["entry"]) + " (price is inside the entry zone now)")
    lines.append("<b>Stop:</b> " + f(p["stop"]) + " (" + f(risk) + " away" + atr_txt + ")")
    for i, (name, lvl) in enumerate(p["targets"], 1):
        est = " (estimate)" if "estimate" in str(name) else ""
        lines.append("<b>TP" + str(i) + ":</b> " + f(lvl) + "  " + e(str(name)) + est + " " + DOT + " " + format(abs(lvl - p["entry"]) / risk, ".2f") + "R")
    lines.append("<b>Size:</b> " + size)
    lines.append("")
    lines.append("\u26A0\uFE0F News NOT verified: check an economic calendar first.")
    lines.append("This is a checklist result, not a prediction. Backtests of these rules showed no proven edge.")
    lines.append("Valid for " + str(cfg.get("expire_minutes", 15)) + " minutes. You place any trade yourself in MT5.")
    return "\n".join(lines)


class Bot:
    def __init__(self, cfg):
        self.cfg = cfg
        self.token = cfg["token"]
        self.chat = int(cfg["chat_id"])
        self.last_error = None
        self.ignored = 0

    def api(self, method, params=None, timeout=15):
        return call(self.token, method, params, timeout)

    def send(self, text, buttons=None):
        params = {"chat_id": self.chat, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}
        if buttons:
            params["reply_markup"] = {"inline_keyboard": buttons}
        res = self.api("sendMessage", params)
        if not res.get("ok"):
            self.last_error = res.get("description", "send failed")
        return bool(res.get("ok"))

    def answer(self, cqid, text):
        self.api("answerCallbackQuery", {"callback_query_id": cqid, "text": text[:190]})

    def clear_buttons(self, mid):
        if mid is not None:
            self.api("editMessageReplyMarkup", {"chat_id": self.chat, "message_id": mid, "reply_markup": {"inline_keyboard": []}})

    def handle(self, u):
        if "callback_query" in u:
            self._callback(u["callback_query"])
        elif "message" in u:
            self._message(u["message"])

    def _callback(self, cq):
        msg = cq.get("message") or {}
        if (msg.get("chat") or {}).get("id") != self.chat:
            self.ignored += 1
            self.answer(cq["id"], "Not authorised")
            return
        act, _, num = str(cq.get("data", "")).partition(":")
        try:
            sid = int(num)
        except ValueError:
            self.answer(cq["id"], "Unknown button")
            return
        mid = msg.get("message_id")
        if act == "take":
            self._take(cq["id"], sid, mid)
        elif act == "skip":
            self._skip(cq["id"], sid, mid)
        else:
            self.answer(cq["id"], "Unknown button")

    def _skip(self, cqid, sid, mid):
        sig = botdb.get(sid)
        if sig and sig["status"] == "sent":
            botdb.set_status(sid, "skipped")
            self.answer(cqid, "Skipped")
            self.clear_buttons(mid)
        else:
            self.answer(cqid, ("Already " + str(sig["status"])) if sig else "Signal not found")

    def _take(self, cqid, sid, mid):
        sig = botdb.get(sid)
        if not sig:
            self.answer(cqid, "Signal not found")
            return
        if sig["status"] != "sent":
            self.answer(cqid, "Already " + str(sig["status"]))
            return
        if botdb.age_minutes(sig) > self.cfg.get("expire_minutes", 15):
            botdb.set_status(sid, "expired")
            self.answer(cqid, "Expired: older than " + str(self.cfg.get("expire_minutes", 15)) + " minutes")
            self.clear_buttons(mid)
            return
        test = str(sig.get("setup") or "").startswith("TEST")
        try:
            tid = journal.add_trade({
                "symbol": sig["symbol"], "direction": sig["direction"], "entry": sig["entry"], "stop": sig["stop"],
                "tp1": sig["tp1"], "tp2": sig["tp2"], "tp3": sig["tp3"], "risk_pct": sig["risk_pct"], "lots": sig["lots"],
                "source": "simulated" if test else "demo_manual", "setup": sig["setup"], "session": sig["session"],
                "notes": "from Telegram signal #" + str(sid)})
        except ValueError as ex:
            self.answer(cqid, "Could not log: " + str(ex)[:150])
            return
        botdb.set_status(sid, "taken", tid)
        self.answer(cqid, "Logged as journal trade #" + str(tid))
        self.clear_buttons(mid)
        g = lambda v: "%.10g" % v
        tps = ", ".join("TP%d %s" % (i, g(sig["tp%d" % i])) for i in (1, 2, 3) if sig.get("tp%d" % i) is not None)
        vol = (str(sig["lots"]) + " lots") if sig.get("lots") else "your own size (no safe lot size was calculated)"
        self.send("Logged as journal trade <b>#" + str(tid) + "</b>" + (" (TEST: delete it from the journal)" if test else "") + ".\n"
                  "Place it yourself in MT5 (demo): <b>" + html.escape(sig["direction"]) + " " + html.escape(sig["symbol"]) + "</b>, volume " + vol +
                  ", stop loss " + g(sig["stop"]) + ", take profit one of: " + tps + ".\n"
                  "When it ends: /close " + str(tid) + " EXITPRICE")

    def _message(self, m):
        if (m.get("chat") or {}).get("id") != self.chat:
            self.ignored += 1
            return
        parts = (m.get("text") or "").split()
        if not parts or not parts[0].startswith("/"):
            self.send("Use /help to see the commands.")
            return
        cmd = parts[0].split("@")[0].lower()
        if cmd in ("/start", "/help"):
            self.send(HELP)
        elif cmd == "/open":
            rows = [t for t in journal.list_trades() if t["status"] == "open"]
            if not rows:
                self.send("No open trades in the journal.")
            else:
                self.send("<b>Open trades</b>\n" + "\n".join(
                    "#%d %s %s entry %s stop %s" % (t["id"], t["direction"], html.escape(t["symbol"]), "%.10g" % t["entry"], "%.10g" % t["stop"]) for t in rows))
        elif cmd == "/close":
            if len(parts) != 3:
                self.send("Usage: /close ID PRICE, for example /close 3 3571.20")
                return
            try:
                r = journal.close_trade(int(parts[1]), parts[2], notes="closed from Telegram")
            except (ValueError, TypeError) as ex:
                self.send("Could not close: " + html.escape(str(ex)))
                return
            self.send("Trade #%s closed at %s: <b>%+.2fR</b>" % (html.escape(parts[1]), html.escape(parts[2]), r))
        elif cmd == "/stats":
            o = journal.stats()["overall"]
            if not o:
                self.send("No closed trades yet.")
            else:
                pf = "no losses" if o["profit_factor"] is None else "%.2f" % o["profit_factor"]
                self.send("<b>Journal results</b>\nClosed trades: %d\nWin rate: %.0f%%\nAverage R: %+.2f\nProfit factor: %s\nTotal R: %+.1f\nMax drawdown: %.1fR%s" % (
                    o["n"], o["win_rate"], o["avg_r"], pf, o["total_r"], o["max_drawdown_r"],
                    "\nUnder about 100 trades these numbers are mostly luck." if o["n"] < 100 else ""))
        elif cmd == "/signals":
            rows = botdb.recent(5)
            self.send("<b>Recent signals</b>\n" + ("\n".join("#%d %s %s %s (%s)" % (s["id"], s["direction"], html.escape(s["symbol"]), html.escape(str(s["grade"])), s["status"]) for s in rows) if rows else "None yet."))
        elif cmd == "/status":
            st = botdb.read_status() or {}
            self.send("<b>Bot status</b>\nTelegram: %s\nLast scan: %s\nAlerts today: %d\nScan problem: %s" % (
                html.escape(str(st.get("telegram", "-"))), html.escape(str(st.get("last_scan") or "none yet")),
                botdb.count_today(), html.escape(str(st.get("scan_error") or "none"))))
        else:
            self.send("Unknown command. Use /help.")
