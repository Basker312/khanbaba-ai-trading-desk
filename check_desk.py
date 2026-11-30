import urllib.request
from pathlib import Path

web = Path(r".\web")
print("FILES ON DISK")
for n in ("desk.html", "desk.css", "desk_core.js", "desk_chart.js", "desk_ui.js"):
    p = web / n
    print(f"  {n:<14} " + (f"{p.stat().st_size:>7} bytes" if p.exists() else "MISSING"))

print("\nWHAT THE SERVER ANSWERS")
for path in ("/", "/desk", "/deskfiles/desk.css", "/deskfiles/desk_core.js", "/deskfiles/desk_chart.js", "/deskfiles/desk_ui.js",
             "/api/status", "/api/symbols", "/api/radar?focus=&since=1e12", "/api/news?symbol=XAUUSD", "/api/sessions"):
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000" + path, timeout=20) as r:
            body = r.read()
            title = ""
            if path in ("/", "/desk"):
                t = body.decode("utf-8", "ignore")
                title = "  title: " + t.split("<title>")[1].split("</title>")[0] if "<title>" in t else ""
            print(f"  {path:<34} HTTP {r.status}  {len(body):>7} bytes{title}")
    except Exception as e:
        print(f"  {path:<34} FAILED: {e}")
