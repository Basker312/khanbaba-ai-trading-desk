"""One-time Telegram setup. The token is typed hidden and saved only in config/telegram.json."""
import getpass
import json
import time
from pathlib import Path

from app.core.telegram_api import call

CFG = Path(__file__).resolve().parent / "config" / "telegram.json"


def main():
    print("1) In Telegram open @BotFather, send /newbot and follow the steps.")
    print("2) Paste the token it gives you below. It will not be shown on screen.")
    token = getpass.getpass("Token: ").strip()
    me = call(token, "getMe")
    if not me.get("ok"):
        print("Telegram rejected that token:", me.get("description"))
        return
    user = me["result"]["username"]
    print("Bot found: @" + user)
    call(token, "deleteWebhook")
    print("3) In Telegram open t.me/" + user + ", press START and type: hi")
    print("Waiting up to 3 minutes for your message ...")
    end, offset, chat = time.time() + 180, None, None
    while time.time() < end and chat is None:
        params = {"timeout": 10, "allowed_updates": ["message"]}
        if offset is not None:
            params["offset"] = offset
        res = call(token, "getUpdates", params, timeout=20)
        if not res.get("ok"):
            time.sleep(2)
            continue
        for u in res.get("result", []):
            offset = u["update_id"] + 1
            m = u.get("message") or {}
            if (m.get("chat") or {}).get("type") == "private":
                chat = m["chat"]
                who = (m.get("from") or {})
                break
    if chat is None:
        print("No message arrived. Run this again and send 'hi' to your bot.")
        return
    name = " ".join(x for x in (who.get("first_name"), who.get("last_name")) if x) or "(no name)"
    print("Message received from: " + name + (" (@" + who["username"] + ")" if who.get("username") else ""))
    if input("Is that you? Only this chat will be allowed to use the bot. (y/n): ").strip().lower() != "y":
        print("Cancelled. Nothing was saved.")
        return
    cfg = {"token": token, "chat_id": chat["id"], "scan_minutes": 10, "min_score": 70,
           "cooldown_hours": 4, "max_per_day": 5, "expire_minutes": 15}
    CFG.parent.mkdir(exist_ok=True)
    CFG.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    ok = call(token, "sendMessage", {"chat_id": chat["id"], "text": "KHANBABA bot connected. Only this chat can use it. Send /help."}).get("ok")
    print("Saved to config\\telegram.json. Do not share that file." + (" A test message was sent." if ok else " (The test message failed.)"))


main()
