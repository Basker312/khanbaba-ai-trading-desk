import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
JS = ["desk_core.js", "desk_chart.js", "desk_ui.js", "desk_zones.js", "desk_tabs.js", "desk_assist.js"]


def test_every_element_the_scripts_look_up_exists():
    html = (WEB / "desk.html").read_text(encoding="utf-8-sig")
    sources = {n: (WEB / n).read_text(encoding="utf-8-sig") for n in JS}
    ids = set(re.findall(r'id="([A-Za-z0-9_]+)"', html))
    for src in sources.values():
        ids |= set(re.findall(r'id="([A-Za-z0-9_]+)"', src))
    missing = []
    for name, src in sources.items():
        for i in re.findall(r'\$\("([A-Za-z0-9_]+)"\)', src):
            if i not in ids:
                missing.append(name + ": " + i)
    assert not missing, missing


def test_all_files_are_complete_and_linked():
    html = (WEB / "desk.html").read_text(encoding="utf-8-sig")
    for name in JS:
        assert "END OF FILE" in (WEB / name).read_text(encoding="utf-8-sig"), name + " is cut off"
        assert "/deskfiles/" + name in html, name + " is not linked in desk.html"
    assert "/deskfiles/desk.css" in html
