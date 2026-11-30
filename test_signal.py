"""Sends a clearly labelled TEST signal so you can try the TAKE and SKIP buttons. Not a real setup."""
from app.core import botdb
from app.core.telegram_bot import Bot, load_cfg, build_text, signal_fields

cfg = load_cfg()
bot = Bot(cfg)
r = {"symbol": "XAUUSD", "digits": 2, "grade": "TEST", "score": 0, "overlap": False, "active_sessions": ["London"],
     "atrs": {"M15": 2.0}, "struct": {"D1": {"bias": "Bearish"}, "H4": {"bias": "Bearish"}},
     "plan": {"direction": "SELL", "entry": 3572.0, "stop": 3580.0, "zone": {"tf": "H1", "bottom": 3570.0, "top": 3574.0},
              "in_zone": True, "targets": [["Prev day low", 3560.0], ["2R estimate", 3556.0]], "rr": 1.5,
              "risk_percent": 0.5, "balance": 1000.0, "size": {"ok": True, "lots": 0.05, "risk_amount": 5.0}}}
f = signal_fields(r)
f["setup"] = "TEST signal"
sid = botdb.add_signal(f)
ok = bot.send(build_text(sid, r, cfg, test=True),
              [[{"text": "\u2705 TAKE (log it)", "callback_data": "take:" + str(sid)},
                {"text": "\u274C SKIP", "callback_data": "skip:" + str(sid)}]])
print("Test signal sent." if ok else "Failed: " + str(bot.last_error))
