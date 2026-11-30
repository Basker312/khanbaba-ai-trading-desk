from app.core.telegram_bot import Bot, build_text, signal_fields

CFG = {"token": "x", "chat_id": 111, "expire_minutes": 15}


def fake():
    return {"symbol": "XAU<USD", "digits": 2, "grade": "B (caution)", "score": 74.0, "overlap": False,
            "active_sessions": ["London"], "atrs": {"M15": 2.0},
            "struct": {"D1": {"bias": "Bearish"}, "H4": {"bias": "Bearish"}},
            "plan": {"direction": "SELL", "entry": 3572.0, "stop": 3580.0,
                     "zone": {"tf": "H1", "bottom": 3570.0, "top": 3574.0}, "in_zone": True,
                     "targets": [["Prev day low", 3560.0], ["2R estimate", 3556.0]], "rr": 1.5,
                     "risk_percent": 0.5, "balance": 1000.0,
                     "size": {"ok": True, "lots": 0.05, "risk_amount": 5.0}}}


def test_text_is_escaped_and_has_the_facts():
    t = build_text(7, fake(), CFG)
    assert "XAU&lt;USD" in t and "XAU<USD" not in t
    assert "SELL SETUP" in t and "3580.00" in t and "1.50R" in t
    assert "NOT verified" in t and "no proven edge" in t
    assert "(estimate)" in t


def test_signal_fields():
    f = signal_fields(fake())
    assert f["lots"] == 0.05 and f["tp1"] == 3560.0 and f["tp2"] == 3556.0 and f["tp3"] is None
    assert f["session"] == "London"


def make_bot():
    b = Bot(CFG)
    calls = []
    b.api = lambda m, p=None, timeout=15: calls.append((m, p)) or {"ok": True}
    return b, calls


def test_messages_from_other_chats_are_ignored():
    b, calls = make_bot()
    b.handle({"update_id": 1, "message": {"chat": {"id": 222}, "text": "/open"}})
    assert calls == [] and b.ignored == 1


def test_buttons_from_other_chats_are_refused():
    b, calls = make_bot()
    b.handle({"update_id": 2, "callback_query": {"id": "c1", "data": "take:1", "message": {"chat": {"id": 222}, "message_id": 5}}})
    assert [c[0] for c in calls] == ["answerCallbackQuery"]
