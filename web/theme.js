(function(){
  const $ = id => document.getElementById(id);

  const BASE_CSS = `
:root{--bg:#060a12;--panel:#0d1524;--panel2:#12203a;--line:#1b2a45;--txt:#e8eef9;--mut:#7d8fae;--green:#2dd4a0;--red:#fb7185;--yel:#fbbf24;--blue:#38bdf8;--purple:#a78bfa}
body{background:radial-gradient(1100px 520px at 12% -8%,#10213f 0%,#060a12 58%) fixed,#060a12;color:var(--txt)}
header{background:linear-gradient(90deg,#0a1322,#0c1b33);border-bottom:1px solid var(--line)}
h1{font-size:15px;letter-spacing:.08em}
h1 small{color:var(--yel);border:1px solid #4a3a12;border-radius:10px;padding:1px 9px;font-size:11px;letter-spacing:.04em}
.clock b{color:var(--blue)}
.panel{background:linear-gradient(180deg,var(--panel2),var(--panel));border:1px solid var(--line);border-radius:12px;box-shadow:0 8px 24px rgba(0,0,0,.35)}
.panel h2{color:var(--blue);letter-spacing:.14em}
input,select,button{background:#0a1322;border:1px solid var(--line);color:var(--txt)}
button{background:linear-gradient(180deg,#17294d,#10203c)}
button:hover{border-color:var(--blue);background:#17294d}
tr[data-sym]:hover{background:#13233f}
tr.sel{background:#183059}
#tfbtns button.on{background:var(--blue);border-color:var(--blue);color:#04121f}
.banner.buy{background:#0b2d28;border-color:var(--green)}
.banner.sell{background:#321320;border-color:var(--red)}
.banner.wait{background:#33280e;border-color:var(--yel)}
.banner.no{background:#101a2d;border-color:var(--line)}
.scard.on{background:#0b2d28}
`;

  const LAYOUT_CSS = `
.kbdeck{display:flex;flex-direction:column;height:100vh;overflow:hidden}
.kbdeck header,.kbdeck #livebar{flex:none}
.kbdeck #livebar{position:static!important;background:#08111f!important;border-bottom:1px solid var(--line)!important}
.kbdeck #deck{flex:1;min-height:0;display:grid;grid-template-columns:268px minmax(0,1fr) 380px;gap:10px;padding:10px}
.kbdeck .dcol{display:flex;flex-direction:column;gap:10px;min-height:0;min-width:0}
.kbdeck .dcol>.panel{margin:0;overflow:auto;min-height:0}
.kbdeck .dcol>.fill{flex:1 1 0}
.kbdeck #chartpanel{display:flex;flex-direction:column;flex:1.25 1 0;overflow:hidden}
.kbdeck .chartrow{display:flex;gap:10px;flex:1 1 0;min-height:240px}
.kbdeck #chartbox{flex:1 1 0;min-width:0;min-height:220px;height:auto!important;overflow:hidden}
.kbdeck #chartpanel>.note:not(#chartmsg){display:none}
.kbdeck .zonebox{width:214px;flex:none;border-left:1px solid var(--line);padding-left:10px;display:flex;flex-direction:column;min-height:0}
.kbdeck .zonebox .zh{font-size:11px;letter-spacing:.14em;color:var(--blue);font-weight:600;margin-bottom:4px}
.kbdeck #zonestate{font-size:12px;line-height:1.4;margin-bottom:6px}
.kbdeck #zonebody{flex:1;min-height:120px;overflow:auto}
.lad{position:relative}
.lb{position:absolute;left:10px;width:20px}
.lz{position:absolute;left:4px;width:32px;border:1px solid var(--yel);background:rgba(251,191,36,.22);border-radius:3px}
.lt{position:absolute;left:4px;width:32px;height:2px}
.ll{position:absolute;left:44px;right:0;font-size:11px;white-space:nowrap;line-height:14px}
.ln{position:absolute;left:0;right:0;height:0;border-top:1px dashed #e8eef9;opacity:.9}
.lnm{position:absolute;left:-2px;font-size:10px;line-height:10px;color:#e8eef9}
.kbdeck .tabpanel{flex:1 1 0;display:flex;flex-direction:column}
.kbdeck .dcol>.tabpanel{overflow:hidden}
.kbdeck .tabs{display:flex;gap:6px;padding-bottom:8px;border-bottom:1px solid var(--line);margin-bottom:8px;flex:none}
.kbdeck .tabs button{border-radius:8px;padding:5px 14px;font-weight:600}
.kbdeck .tabs button.on{background:var(--blue);color:#04121f;border-color:var(--blue)}
.kbdeck .tabbody{flex:1;min-height:0;overflow:auto}
.kbdeck .tabbody>.panel{background:none;border:0;box-shadow:none;padding:0;margin:0}
.kbdeck .tabbody>.panel>h2{display:none}
.dialrow{display:flex;gap:8px;align-items:center}
.dialrow svg{width:172px;height:172px;flex:none}
.lg{display:flex;gap:7px;align-items:flex-start;margin:5px 0;font-size:12px;line-height:1.3}
.lg i{width:10px;height:10px;border-radius:3px;margin-top:3px;flex:none}
.lg b{font-size:13px}
.sigrow{display:flex;justify-content:space-between;gap:6px;font-size:12px;padding:3px 0;border-bottom:1px solid var(--line)}
@media(max-width:1100px){.kbdeck{height:auto;overflow:auto}.kbdeck #deck{grid-template-columns:1fr}.kbdeck .dcol>.panel{overflow:visible}}
`;

  const st = document.createElement("style");
  st.id = "kbtheme";
  st.textContent = BASE_CSS;
  document.head.appendChild(st);
  document.title = "KHANBABA AI Market Analyst";

  // ---------- find the existing panels ----------
  const panelOf = id => { const el = $(id); return el ? el.closest(".panel") : null; };
  const P = {watch: panelOf("wl"), chart: panelOf("chartbox"), analysis: panelOf("analysis"),
             ticket: panelOf("ticketbody"), journal: $("journalpanel"), scanner: panelOf("scan")};
  const main = document.querySelector("main");
  if(!main || Object.keys(P).some(k => !P[k])){ console.warn("theme: layout skipped, a panel was not found"); return; }
  st.textContent = BASE_CSS + LAYOUT_CSS;
  document.body.classList.add("kbdeck");

  const mk = (cls, id) => { const d = document.createElement("div"); if(cls) d.className = cls; if(id) d.id = id; return d; };
  const deck = mk("", "deck"), L = mk("dcol"), C = mk("dcol"), R = mk("dcol");
  deck.append(L, C, R);
  main.parentNode.insertBefore(deck, main);
  main.style.display = "none";   // the old (now empty) layout stays in the page but hidden

  // ---------- left column ----------
  P.watch.classList.add("fill");
  const sig = mk("panel", "sigpanel");
  sig.innerHTML = '<h2>Signals <span id="botdot" class="lbtag mut">phone alerts: off</span></h2><div id="sigbody"></div>';
  sig.style.maxHeight = "38%";
  L.append(P.watch, sig);

  // ---------- centre: chart + trade zone, then tabs ----------
  P.chart.id = "chartpanel";
  const box = $("chartbox");
  const row = mk("chartrow");
  box.parentNode.insertBefore(row, box);
  row.appendChild(box);
  const zone = mk("zonebox");
  zone.innerHTML = '<div class="zh">TRADE ZONE</div><div id="zonestate"></div><div id="zonebody"></div>';
  row.appendChild(zone);

  const tabs = mk("panel tabpanel");
  tabs.innerHTML = '<div class="tabs"><button data-tab="analysis" class="on">Analysis</button><button data-tab="journal">Journal</button><button data-tab="scanner">Scanner</button></div><div class="tabbody"></div>';
  const tb = tabs.querySelector(".tabbody");
  tb.append(P.analysis, P.journal, P.scanner);
  function showTab(n){
    ["analysis", "journal", "scanner"].forEach(k => { P[k].style.display = k === n ? "block" : "none"; });
    tabs.querySelectorAll("button[data-tab]").forEach(b => b.classList.toggle("on", b.dataset.tab === n));
  }
  tabs.addEventListener("click", e => { const b = e.target.closest("button[data-tab]"); if(b) showTab(b.dataset.tab); });
  C.append(P.chart, tabs);
  showTab("analysis");

  // show the Analysis tab whenever an analysis is started
  const prevAnalyze = analyze;
  analyze = function(sym){ showTab("analysis"); return prevAnalyze(sym); };

  // ---------- right column: session clock + ticket ----------
  const clock = mk("panel", "clockpanel");
  clock.innerHTML = '<h2>Session clock <span class="mut" style="letter-spacing:0;text-transform:none">24-hour dial</span></h2><div class="dialrow"><svg id="dial" viewBox="0 0 260 260"></svg><div id="dialkey" style="flex:1;min-width:0"></div></div><div class="mut" style="font-size:11px;margin-top:4px">Overlap = London and New York both open: usually the busiest hours.</div>';
  P.ticket.classList.add("fill");
  R.append(clock, P.ticket);

  // ---------- session clock ----------
  const CFG = {tz: "Asia/Karachi", sessions: {
    "Asian": {tz: "Asia/Tokyo", start: "09:00", end: "18:00"},
    "London": {tz: "Europe/London", start: "08:00", end: "17:00"},
    "New York": {tz: "America/New_York", start: "08:00", end: "17:00"}}};
  fetch("/api/session-config").then(r => r.json()).then(j => {
    if(j && j.sessions){ CFG.sessions = j.sessions; if(j.display_timezone) CFG.tz = j.display_timezone; }
  }).catch(() => {});

  const COL = {"Asian": "#a78bfa", "London": "#2dd4a0", "New York": "#fbbf24", "Overlap": "#f472b6"};
  const RAD = {"Asian": 92, "London": 78, "New York": 64, "Overlap": 50};

  function parts(ms, tz){
    const f = new Intl.DateTimeFormat("en-GB", {timeZone: tz, hourCycle: "h23", weekday: "short", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit"});
    const o = {};
    f.formatToParts(new Date(ms)).forEach(p => { o[p.type] = p.value; });
    return o;
  }
  function offMin(ms, tz){
    const p = parts(ms, tz);
    return (Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second) - Math.floor(ms / 1000) * 1000) / 60000;
  }
  function localToMs(y, mo, d, h, mi, tz){
    const g = Date.UTC(y, mo - 1, d, h, mi);
    let ms = g - offMin(g, tz) * 60000;
    ms = g - offMin(ms, tz) * 60000;
    return ms;
  }
  function minOfDay(ms, tz){ const p = parts(ms, tz); return (+p.hour) * 60 + (+p.minute) + (+p.second) / 60; }
  const ang = m => m / 1440 * 360;
  function polar(r, a){ const t = (a - 90) * Math.PI / 180; return [130 + r * Math.cos(t), 130 + r * Math.sin(t)]; }
  function arc(r, a1, a2){
    const span = ((a2 - a1) % 360 + 360) % 360;
    if(span < 0.5) return "";
    const p1 = polar(r, a1), p2 = polar(r, a2);
    return "M " + p1[0].toFixed(2) + " " + p1[1].toFixed(2) + " A " + r + " " + r + " 0 " + (span > 180 ? 1 : 0) + " 1 " + p2[0].toFixed(2) + " " + p2[1].toFixed(2);
  }
  function windows(now){
    const out = {};
    Object.keys(CFG.sessions).forEach(name => {
      const s = CFG.sessions[name], p = parts(now, s.tz);
      let pp = p, off = 0; while((pp.weekday === "Sat" || pp.weekday === "Sun") && off < 3){ off += 1; pp = parts(now + off * 86400000, s.tz); }
      const a = s.start.split(":").map(Number), b = s.end.split(":").map(Number);
      out[name] = {s: localToMs(+pp.year, +pp.month, +pp.day, a[0], a[1], s.tz), e: localToMs(+pp.year, +pp.month, +pp.day, b[0], b[1], s.tz)};
    });
    const Lo = out["London"], Ny = out["New York"];
    out["Overlap"] = (Lo && Ny && Math.max(Lo.s, Ny.s) < Math.min(Lo.e, Ny.e)) ? {s: Math.max(Lo.s, Ny.s), e: Math.min(Lo.e, Ny.e)} : null;
    return out;
  }

  function drawDial(){
    const now = Date.now(), W = windows(now);
    let s = '<circle cx="130" cy="130" r="112" fill="none" stroke="#1b2a45" stroke-width="1"/>';
    for(let h = 0; h < 24; h++){
      const a = h * 15, big = h % 3 === 0;
      const p1 = polar(big ? 103 : 107, a), p2 = polar(112, a);
      s += '<line x1="' + p1[0].toFixed(1) + '" y1="' + p1[1].toFixed(1) + '" x2="' + p2[0].toFixed(1) + '" y2="' + p2[1].toFixed(1) + '" stroke="' + (big ? "#7d8fae" : "#2a3d5f") + '" stroke-width="' + (big ? 1.6 : 1) + '"/>';
      if(h % 6 === 0){
        const t = polar(119, a);
        s += '<text x="' + t[0].toFixed(1) + '" y="' + t[1].toFixed(1) + '" text-anchor="middle" dominant-baseline="middle" font-size="15" font-weight="600" fill="#9fb0cc">' + h + '</text>';
      }
    }
    Object.keys(RAD).forEach(n => {
      const r = RAD[n];
      s += '<circle cx="130" cy="130" r="' + r + '" fill="none" stroke="#12203a" stroke-width="9"/>';
      const w = W[n];
      if(!w) return;
      const d = arc(r, ang(minOfDay(w.s, CFG.tz)), ang(minOfDay(w.e, CFG.tz)));
      if(!d) return;
      const act = now >= w.s && now < w.e;
      s += '<path d="' + d + '" fill="none" stroke="' + COL[n] + '" stroke-width="' + (act ? 10 : 9) + '" opacity="' + (act ? 1 : 0.38) + '"/>';
    });
    const na = ang(minOfDay(now, CFG.tz)), hp = polar(104, na);
    s += '<line x1="130" y1="130" x2="' + hp[0].toFixed(1) + '" y2="' + hp[1].toFixed(1) + '" stroke="#e8eef9" stroke-width="2.5" stroke-linecap="round"/><circle cx="' + hp[0].toFixed(1) + '" cy="' + hp[1].toFixed(1) + '" r="4.5" fill="#e8eef9"/>';
    const t = new Date(now).toLocaleTimeString("en-GB", {timeZone: CFG.tz, hour12: false});
    const lab = CFG.tz === "Asia/Karachi" ? "PAKISTAN" : CFG.tz.split("/").pop().replace("_", " ").toUpperCase();
    s += '<circle cx="130" cy="130" r="38" fill="#0a1322" stroke="#1b2a45"/><text x="130" y="127" text-anchor="middle" font-size="17" font-weight="700" fill="#e8eef9">' + t + '</text><text x="130" y="145" text-anchor="middle" font-size="10" fill="#7d8fae">' + lab + '</text>';
    $("dial").innerHTML = s;

    let k = "";
    ["Asian", "London", "New York", "Overlap"].forEach(n => {
      let status = "-", cls = "mut", tx = "";
      try{
        const sv = (typeof SESS !== "undefined" && SESS && SESS.sessions) ? SESS.sessions[n] : null;
        if(sv){
          const tt = sv.active ? sv.end : sv.start;
          status = sv.active ? "OPEN" : "CLOSED";
          cls = sv.active ? "pos" : "mut";
          if(tt) tx = (sv.active ? "closes " : "opens ") + fmtPKT(tt) + " PKT &middot; " + dur(new Date(tt) - Date.now());
        }
      }catch(e){}
      if(W[n] === null && tx === "") tx = "no session today";
      k += '<div class="lg"><i style="background:' + COL[n] + '"></i><div><b>' + (n === "Overlap" ? "London/NY overlap" : n) + '</b> <span class="' + cls + '">' + status + '</span><div class="mut">' + tx + '</div></div></div>';
    });
    $("dialkey").innerHTML = k;
  }

  // ---------- trade zone ladder ----------
  function drawZone(){
    const sb = $("zonestate"), body = $("zonebody");
    if(!sb || !body) return;
    const KBn = window.KB || {}, a = KBn.lastA, tick = KBn.tick;
    if(!a){ sb.innerHTML = ""; body.innerHTML = '<div class="mut" style="font-size:12px;line-height:1.5">Press Analyze to see where the trade area is.</div>'; return; }
    const p = a.plan, dec = a.decision, d = a.digits, f = v => Number(v).toFixed(d);
    if(!p || dec === "NO TRADE"){
      sb.innerHTML = '<span class="chip">' + esc(a.symbol) + '</span> <b class="mut">NO TRADE AREA</b>';
      body.innerHTML = '<div class="mut" style="font-size:12px;line-height:1.5">No entry, stop or targets are drawn, because the checks failed. See "Why" in the Analysis tab.</div>';
      return;
    }
    const ready = dec.indexOf("SETUP") >= 0, buy = p.direction === "BUY";
    const risk = Math.abs(p.entry - p.stop);
    const rOf = v => Math.abs(v - p.entry) / risk;
    const now = tick ? tick.bid : a.price;

    const lv = [{n: "STOP", v: p.stop, c: "#fb7185", r: -1}, {n: "ENTRY", v: p.entry, c: "#e8eef9"}];
    p.targets.forEach((t, i) => lv.push({n: "TP" + (i + 1), v: t[1], c: "#2dd4a0", r: rOf(t[1])}));
    const prices = lv.map(x => x.v).concat([now]);
    if(p.zone){ prices.push(p.zone.top, p.zone.bottom); }
    let mx = Math.max.apply(null, prices), mn = Math.min.apply(null, prices);
    const pad = (mx - mn) * 0.06 || 1;
    mx += pad; mn -= pad;
    const H = Math.max(150, body.clientHeight - 6);
    const y = v => (mx - v) / (mx - mn) * H;

    let rel;
    if(p.zone){
      if(now >= p.zone.bottom && now <= p.zone.top) rel = "Price is inside the entry zone.";
      else if(now > p.zone.top) rel = f(now - p.zone.top) + " above the entry zone.";
      else rel = f(p.zone.bottom - now) + " below the entry zone.";
    } else { rel = "Entry at the current price."; }
    sb.innerHTML = '<b class="' + (ready ? "pos" : "warn") + '">' + (ready ? "READY" : "NOT READY") + '</b> &middot; <b class="' + (buy ? "pos" : "neg") + '">' + esc(p.direction) + '</b> ' + esc(a.symbol) +
      '<div class="mut">Bid ' + f(now) + ' &middot; ' + rel + ' Profit if price ' + (buy ? "rises." : "falls.") + '</div>';

    const yE = y(p.entry), yS = y(p.stop), yT = y(p.targets[p.targets.length - 1][1]);
    const band = (top, hh, bg) => '<div class="lb" style="top:' + top.toFixed(1) + 'px;height:' + Math.max(1, hh).toFixed(1) + 'px;background:' + bg + '"></div>';
    let h = band(Math.min(yE, yS), Math.abs(yE - yS), "rgba(251,113,133,.5)") + band(Math.min(yE, yT), Math.abs(yE - yT), "rgba(45,212,160,.45)");
    if(p.zone){
      const zt = y(p.zone.top), zb = y(p.zone.bottom);
      h += '<div class="lz" style="top:' + zt.toFixed(1) + 'px;height:' + Math.max(3, zb - zt).toFixed(1) + 'px"></div>';
    }
    const items = lv.map(x => ({y: y(x.v), n: x.n, t: f(x.v), c: x.c, r: x.r}));
    if(p.zone) items.push({y: y((p.zone.top + p.zone.bottom) / 2), n: "ZONE", t: f(p.zone.bottom) + " to " + f(p.zone.top), c: "#fbbf24"});
    items.forEach(it => { h += '<div class="lt" style="top:' + (it.y - 1).toFixed(1) + 'px;background:' + it.c + '"></div>'; });
    items.sort((m, n) => m.y - n.y);
    let prev = -100;
    items.forEach(it => { it.ly = Math.max(it.y, prev + 15); prev = it.ly; });
    items.forEach(it => {
      const rr = it.r == null ? "" : ' <span class="mut">' + (it.r < 0 ? "-1R" : it.r.toFixed(2) + "R") + '</span>';
      h += '<div class="ll" style="top:' + (it.ly - 7).toFixed(1) + 'px;color:' + it.c + '"><b>' + it.n + '</b> ' + it.t + rr + '</div>';
    });
    const yN = y(now);
    h += '<div class="ln" style="top:' + yN.toFixed(1) + 'px"></div><div class="lnm" style="top:' + (yN - 5).toFixed(1) + 'px">&#9654;</div>';
    body.innerHTML = '<div class="lad" style="height:' + Math.max(H, prev + 12) + 'px;' + (ready ? "" : "opacity:.65") + '">' + h + '</div>';
  }

  // ---------- AI signals panel (Telegram bot, set up in the next step) ----------
  async function pollBot(){
    const dot = $("botdot"), bodyEl = $("sigbody");
    try{
      const res = await fetch("/api/bot");
      if(!res.ok) throw new Error("not set up");
      const j = await res.json();
      if(!j.configured) throw new Error("not configured");
      dot.className = "lbtag " + (j.running ? "pos" : "neg");
      dot.textContent = j.running ? "ONLINE" : "OFFLINE";
      let h = '<div class="mut" style="font-size:12px;margin-bottom:4px">Telegram: ' + esc(j.telegram || "-") + ' &middot; alerts today ' + (j.alerts_today || 0) +
        (j.last_scan ? ' &middot; last scan ' + new Date(j.last_scan).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hour12: false}) : "") + '</div>';
      (j.signals || []).slice(0, 8).forEach(s => {
        h += '<div class="sigrow"><span><b class="' + (s.direction === "BUY" ? "pos" : "neg") + '">' + esc(s.direction) + '</b> ' + esc(s.symbol) + ' <span class="mut">' + esc(s.grade) + '</span></span><span class="mut">' + esc(s.status) + '</span></div>';
      });
      if(!(j.signals || []).length) h += '<div class="mut" style="font-size:12px">No signals yet. "No trade" is the normal state.</div>';
      bodyEl.innerHTML = h;
    }catch(e){
      dot.className = "lbtag mut"; dot.textContent = "phone alerts: off";
      bodyEl.innerHTML = '<div class="mut" style="font-size:12px;line-height:1.5">Phone alerts (Telegram) are off.</div>';
    }
  }

  drawDial(); drawZone(); pollBot();
  setInterval(() => { drawDial(); drawZone(); }, 1000);
  setInterval(pollBot, 15000);
})();
