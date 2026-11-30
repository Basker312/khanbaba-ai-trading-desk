"""Tiny Telegram Bot API client (standard library only). The token never appears in error text."""
import json
import urllib.error
import urllib.request


def call(token, method, params=None, timeout=15):
    url = "https://api.telegram.org/bot" + token + "/" + method
    req = urllib.request.Request(url, data=json.dumps(params or {}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:
            return {"ok": False, "description": "HTTP " + str(e.code)}
    except Exception as e:
        return {"ok": False, "description": type(e).__name__}
