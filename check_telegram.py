import socket
import ssl
import urllib.error
import urllib.request

host = "api.telegram.org"

print("1) DNS lookup ...")
try:
    print("   ok:", sorted({a[4][0] for a in socket.getaddrinfo(host, 443)}))
except Exception as e:
    print("   FAILED:", type(e).__name__, e)

print("2) Secure (TLS) connection and certificate ...")
try:
    ctx = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=10) as s:
        with ctx.wrap_socket(s, server_hostname=host) as t:
            issuer = dict(x[0] for x in t.getpeercert()["issuer"])
            print("   ok:", t.version(), "| certificate issued by:", issuer.get("organizationName"))
except Exception as e:
    print("   FAILED:", type(e).__name__, e)

print("3) Request with a fake token (a 401 or 404 answer means Telegram is reachable) ...")
try:
    urllib.request.urlopen("https://api.telegram.org/bot000:test/getMe", timeout=15)
except urllib.error.HTTPError as e:
    print("   Telegram answered: HTTP", e.code, "-> reachable")
except Exception as e:
    print("   FAILED:", type(e).__name__, e)
else:
    print("   unexpected success")
