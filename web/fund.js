(function(){
  const $ = id => document.getElementById(id);
  const JH = {"X-Khanbaba": "1", "Content-Type": "application/json"};
  const tabs = document.querySelector(".tabs"), host = document.querySelector(".tabbody");
  const row = document.querySelector("#lbprice");
  let D = null, busy = false, lastSym = "";
  const LV = {"CLEAR": "pos", "WARN": "warn", "BLOCK": "neg", "NOT VERIFIED": "warn"};
  const PK = {timeZone: "Asia/Karachi", weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false};
  const pk = iso => iso ? new Date(iso).toLocaleString("en-GB", PK) : "-";
  const safe = u => /^https?:\/\//i.test(u || "") ? u : "";
  const sym = () => { const el = $("lb_sym"); const s = el ? el.textContent.trim() : ""; return s && s !== "-" ? s : ""; };
  function rel(iso){
    const m = (new Date(iso) - Date.now()) / 60000, a = Math.abs(m);
    const t = a < 60 ? Math.round(a) + " min" : a < 1440 ? (a / 60).toFixed(1) + " h" : (a / 1440).toFixed(1) + " d";
    return m >= 0 ? "in " + t : t + " ago";
  }

  const css = document.createElement("style");
  css.textContent = "#fundpanel table{font-size:12px}#fundpanel h3{color:var(--blue);margin:14px 0 4px}#fundpanel .nbox{border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:8px 0}.tg{font-size:10px;letter-spacing:.08em;font-weight:700;border-radius:8px;padding:1px 7px;border:1px solid var(--line)}.tg.official{color:var(--green)}.tg.unofficial{color:var(--yel)}";
  document.head.appendChild(css);

  const panel = document.createElement("div");
  panel.className = "panel";
  panel.id = "fundpanel";
  panel.style.display = "none";
  panel.innerHTML = '<div class="mut">Loading...</div>';
  if(tabs && host){
    const btn = document.createElement("button");
    btn.textContent = "Fundamentals";
    tabs.appendChild(btn);
    host.appendChild(panel);
    tabs.addEventListener("click", e => {
      const b = e.target.closest("button");
      if(!b) return;
      if(b === btn){
        ["analysis", "scan"].forEach(id => { const el = $(id); const p = el && el.closest(".panel"); if(p) p.style.display = "none"; });
        ["journalpanel", "trendpanel", "alertpanel", "radarpanel"].forEach(id => { const el = $(id); if(el) el.style.display = "none"; });
        panel.style.display = "block";
        tabs.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
      } else {
        panel.style.display = "none";
        btn.classList.remove("on");
      }
    });
  }

  let chip = null;
  if(row){
    chip = document.createElement("span");
    chip.id = "news_chip";
    chip.className = "lbtag mut";
    chip.textContent = "News: checking...";
    row.appendChild(chip);
  }

  function render(){
    if(!D) return;
    const r = D.risk, cl = LV[r.level] || "mut";
    if(chip){
      chip.className = "lbtag " + cl;
      chip.textContent = r.level === "CLEAR" ? "News: clear" : r.level === "BLOCK" ? "NEWS BLOCK" : r.level === "WARN" ? "News soon" : "News: NOT VERIFIED";
      chip.title = r.text;
    }
    let h = '<div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center"><div><b>FUNDAMENTAL INTELLIGENCE</b> <span class="chip">' + esc(D.symbol || "-") + ' &middot; ' + esc((D.currencies || []).join(" / ")) + '</span></div><div class="mut" style="font-size:12px">updated ' + pk(D.now) + ' PKT <button id="fd_upd">Update now</button></div></div>';
    h += '<div class="nbox"><b>News risk: <span class="' + cl + '">' + esc(r.level) + '</span></b><div>' + esc(r.text) + '</div>' +
      (r.checked_at ? '<div class="mut" style="font-size:11px">Calendar last read ' + pk(r.checked_at) + ' PKT. Entries are blocked from ' + r.window.before + ' min before to ' + r.window.after + ' min after a high-impact event for these currencies.</div>' : '') + '</div>';
    h += '<div class="nbox"><b>Fundamental bias: <span class="warn">' + esc(D.bias.status) + '</span></b><div class="mut" style="font-size:12px">' + esc(D.bias.text) + '</div></div>';

    h += '<h3>Next events (calendar)</h3>';
    if(!D.events.length) h += '<div class="mut" style="font-size:12px">No upcoming events for ' + esc((D.currencies || []).join(" / ")) + ' in the calendar feed.</div>';
    else {
      h += '<table><thead><tr><th>Time (PKT)</th><th>In</th><th>Cur</th><th>Event</th><th>Impact</th><th>Forecast</th><th>Previous</th><th>Source</th></tr></thead><tbody>';
      D.events.forEach(e => {
        const ic = e.impact === "High" ? "neg" : e.impact === "Medium" ? "warn" : "mut";
        h += '<tr><td>' + pk(e.time) + '</td><td class="mut">' + rel(e.time) + '</td><td>' + esc(e.currency) + '</td><td>' + esc(e.title) + '</td><td class="' + ic + '">' + esc(e.impact) + '</td><td>' + esc(e.forecast || "-") + '</td><td>' + esc(e.previous || "-") + '</td><td><span class="tg ' + esc(e.trust) + '">' + esc(e.trust) + '</span></td></tr>';
      });
      h += '</tbody></table><div class="mut" style="font-size:11px;margin-top:3px">Forecast and previous values are published expectations and past figures, not results. Times are converted to Pakistan time.</div>';
    }

    h += '<h3>Official communications (published, not interpreted)</h3>';
    if(!D.headlines.length) h += '<div class="mut" style="font-size:12px">No official feed is connected for ' + esc((D.currencies || []).join(" / ")) + ', or the feeds could not be read. NOT VERIFIED.</div>';
    else D.headlines.forEach(x => {
      const u = safe(x.url);
      h += '<div class="sigrow" style="align-items:flex-start"><span>' + (u ? '<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer" style="color:var(--blue)">' + esc(x.title) + '</a>' : esc(x.title)) + '<div class="mut" style="font-size:11px">' + esc(x.source_name) + ' <span class="tg ' + esc(x.trust) + '">' + esc(x.trust) + '</span></div>' + (x.summary ? '<div class="mut" style="font-size:11px;margin-top:2px">' + esc(x.summary.slice(0, 600)) + '</div>' : '') + '</span><span class="mut" style="white-space:nowrap">' + (x.published ? pk(x.published) : "-") + '</span></div>';
    });

    h += '<h3>What drives ' + esc(D.symbol || "this market") + '</h3>';
    D.drivers.forEach(d => {
      h += '<div class="sigrow"><span>' + esc(d.name) + '</span><span class="' + (d.covered ? "pos" : "warn") + '">' + (d.covered ? "covered by a verified feed" : d.has_source ? "feed not readable now" : "NOT VERIFIED: no feed connected") + '</span></div>';
    });
    h += '<div class="mut" style="font-size:11px;margin-top:3px">"Covered" means the app can show scheduled events or official statements about this driver. It does not mean the app judges them.</div>';

    h += '<h3>Source status</h3><table><thead><tr><th>Source</th><th>Type</th><th>Status</th><th>Last read (PKT)</th><th>Items</th><th>Problem</th></tr></thead><tbody>';
    D.sources.forEach(s => {
      const st = s.ok === true ? '<span class="pos">OK</span>' : s.ok === false ? '<span class="neg">FAILED</span>' : '<span class="mut">waiting</span>';
      h += '<tr><td>' + esc(s.name) + '</td><td><span class="tg ' + esc(s.trust) + '">' + esc(s.trust) + '</span></td><td>' + st + '</td><td class="mut">' + (s.last_success ? pk(s.last_success) + (s.age_min != null ? " (" + s.age_min + " min ago)" : "") : "never") + '</td><td>' + (s.n == null ? "-" : s.n) + '</td><td class="mut">' + esc(s.error || "") + '</td></tr>';
    });
    h += '</tbody></table><div class="mut" style="font-size:11px;margin-top:4px">Official = published by the institution itself. Unofficial = a public copy of a third-party calendar: it can change or disappear without notice. Add or remove sources in config\\sources.json.</div>';
    panel.innerHTML = h;
  }

  async function load(){
    if(busy) return;
    busy = true;
    try{
      const res = await fetch("/api/news?symbol=" + encodeURIComponent(sym()));
      const j = await res.json();
      if(!res.ok) throw new Error(j.error || "error");
      D = j;
      render();
    }catch(e){
      panel.innerHTML = '<div class="neg">Fundamentals error: ' + esc(e.message) + '</div>';
    }
    busy = false;
  }
  panel.addEventListener("click", async e => {
    if(!e.target.closest("#fd_upd")) return;
    e.target.closest("#fd_upd").disabled = true;
    await fetch("/api/news/refresh", {method: "POST", headers: JH, body: "{}"});
    setTimeout(load, 6000);
    setTimeout(load, 15000);
  });

  setInterval(() => { const s = sym(); if(s && s !== lastSym){ lastSym = s; load(); } }, 1500);
  setInterval(load, 20000);
  load();
})();
// END OF FILE
