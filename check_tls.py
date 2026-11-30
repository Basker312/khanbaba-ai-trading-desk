import socket
import ssl
import urllib.request

print("Proxy settings Python sees:", urllib.request.getproxies() or "none")
print()
ctx = ssl.create_default_context()
for host in ("api.telegram.org", "discord.com", "api.github.com", "www.google.com", "example.com", "pypi.org"):
    try:
        with socket.create_connection((host, 443), timeout=8) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                print(f"{host:<18} OK   {t.version()}")
    except Exception as e:
        print(f"{host:<18} FAIL {type(e).__name__}: {str(e)[:70]}")
