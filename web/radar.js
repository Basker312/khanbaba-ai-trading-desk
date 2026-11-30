(function(){
  const $ = id => document.getElementById(id);
  const deck = $("deck");
  if(!deck){ console.warn("radar: the new layout was not found, skipped"); return; }
  const K = () => (window.KB = window.KB || {});
  const TIER_ORDER = {READY: 0, NEAR: 1, WATCH: 2};
  const BASE_TITLE = document.title;
  const DEMO = location.search.indexOf("radardemo=1") >= 0;

  const css = document.createElement("style");
  css.textContent = `
#radarbar{flex:none;display:flex;gap:10px;align-items:stretch;padding:8px 16px;border-bottom:1px solid var(--line);background:#08111f;overflow-x:auto;min-height:38px}
#radarbar .rlabel{flex:none;align-self:center;font-size:11px;letter-spacing:.14em;color:var(--blue);font-weight:700;line-height:1.3}
.rcard{flex:none;width:318px;border:1px solid var(--line);border-radius:10px;padding:7px 10px;cursor:pointer;font-size:12px;line-height:1.5;background:#0d1524}
.rcard:hover{border-color:var(--blue)}
.rcard.READY{border-color:var(--green);background:#0b2d28;animation:rpulse 1.6s infinite}
.rcard.NEAR{border-color:var(--yel);background:#2a2210}
.rcard.WATCH{background:#0d1a2e}
.rcard .rt{display:flex;justify-content:space-between;gap:8px;align-items:center;margin-bottom:2px}
.rb{font-size:10px;letter-spacing:.1em;font-weight:800;padding:1px 8px;border-radius:8px}
.rb.READY{background:var(--green);color:#04121f}
.rb.NEAR{background:var(--yel);color:#1a1405}
.rb.WATCH{background:#1b2a45;color:var(--blue)}
.rcard .k{color:var(--mut);font-weight:600}
.rcard .rs{color:var(--mut);font-size:11px;margin-top:2px}
@keyframes rpulse{0%,100%{box-shadow:0 0 0 rgba(45,212,160,0)}50%{box-shadow:0 0 14px rgba(45,212,160,.75)}}
#radarpanel table{font-size:12px}
#radarpanel h3{color:var(--blue);margin:12px 0 4px}
#rtoast{position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:160;background:#0b2d28;border:1px solid var(--green);border-radius:10px;padding:10px 14px;max-width:560px;box-shadow:0 8px 30px rgba(0,0,0,.6);font-size:13px;line-height:1.5}
`;
  document.head.appendChild(css);

  const strip = document.createElement("div");
  strip.id = "radarbar";
  deck.parentNode.insertBefore(strip, deck);

  let rows = [], events = [], ok = false, shownT = 0, lastSym = "", manualAt = 0, seenReady = null, lastHtml = "", autoBusy = false;
  const auto = () => { try{ return localStorage.getItem("kb_auto") !== "0"; }catch(e){ return true; } };
  const curSymbol = () => { const el = $("lb_sym"); const s = el ? el.textContent.trim() : ""; return s && s !== "-" ? s : ""; };
  const f = (s, v) => (v == null || isNaN(v)) ? "-" : Number(v).toFixed(s.digits != null ? s.digits : 5);
  const liveBid = s => { if(s.demo) return s.price; const t = (K().ticks || {})[s.symbol]; return t ? t.bid : s.price; };
  const ageMin = s => s.analyzed_at ? Math.max(0, (Date.now() - new Date(s.analyzed_at)) / 60000) : null;
  const agoText = a => a == null ? "-" : a < 1 ? "just now" : Math.round(a) + " min ago";

  // ---------- tab ----------
  const tabs = document.querySelector(".tabs"), host = document.querySelector(".tabbody");
  let tabEl = null;
  if(tabs && host){
    tabEl = document.createElement("div");
    tabEl.className = "panel";
    tabEl.id = "radarpanel";
    tabEl.style.display = "none";
    host.appendChild(tabEl);
    const btn = document.createElement("button");
    btn.textContent = "Radar";
    tabs.appendChild(btn);
    tabs.addEventListener("click", e => {
      const b = e.target.closest("button");
      if(!b) return;
      if(b === btn){
        ["analysis", "scan"].forEach(id => { const el = $(id); const p = el && el.closest(".panel"); if(p) p.style.display = "none"; });
        ["journalpanel", "trendpanel", "alertpanel"].forEach(id => { const el = $(id); if(el) el.style.display = "none"; });
        tabEl.style.display = "block";
        tabs.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
        renderTab();
      } else {
        tabEl.style.display = "none";
        btn.classList.remove("on");
      }
    });
  }

  // ---------- auto-analyze checkbox ----------
  const brow = document.querySelector("#livebar .lbrow");
  if(brow){
    const lab = document.createElement("label");
    lab.style.cssText = "display:flex;gap:5px;align-items:center;font-size:13px;color:var(--mut);cursor:pointer";
    lab.title = "When on: choosing a symbol shows its analysis straight away, and the selected symbol is kept up to date automatically.";
    lab.innerHTML = '<input type="checkbox" id="autochk"> Auto-analyze';
    brow.appendChild(lab);
    const chk = $("autochk");
    chk.checked = auto();
    chk.onchange = () => {
      try{ localStorage.setItem("kb_auto", chk.checked ? "1" : "0"); }catch(e){}
      if(chk.checked){ lastSym = ""; }
    };
  }

  // ---------- facts for the cards ----------
  function dist(s){
    const p = s.plan, z = p && p.zone;
    if(!z) return {state: "market", key: 5, text: "no entry zone: entry at market once M15 and M5 confirm"};
    const bid = liveBid(s);
    if(bid >= z.bottom && bid <= z.top) return {state: "in", key: 0, text: "price is inside the entry zone"};
    const below = bid < z.bottom, d = below ? z.bottom - bid : bid - z.top, edge = below ? z.bottom : z.top;
    const a = s.atr_h1 ? d / s.atr_h1 : null;
    return {state: "away", key: a != null ? a : 99,
      text: "price must " + (below ? "rise" : "fall") + " to " + f(s, edge) + " (" + f(s, d) + " away" + (a != null ? ", " + a.toFixed(1) + " hourly ATR" : "") + ")"};
  }
  function sessionHint(){
    try{
      if(typeof SESS === "undefined" || !SESS || !SESS.sessions) return "";
      const ss = SESS.sessions;
      if(ss["Overlap"] && ss["Overlap"].active) return "London/NY overlap is on (usually the busiest hours)";
      const on = ["London", "New York", "Asian"].filter(n => ss[n] && ss[n].active);
      if(on.length) return on.join(" + ") + " session is open";
      const nx = ["London", "New York", "Asian"].filter(n => ss[n] && ss[n].start).map(n => ({n: n, t: new Date(ss[n].start)})).sort((a, b) => a.t - b.t)[0];
      return nx ? "quiet now: " + nx.n + " opens in " + dur(nx.t - Date.now()) : "";
    }catch(e){ return ""; }
  }
  function closedNote(sym){
    try{
      if(/^(BTC|ETH|LTC|XRP|SOL|DOGE|ADA|BNB)/.test(sym)) return "";
      const fx = (typeof SESS !== "undefined" && SESS) ? SESS.forex : null;
      if(fx && !fx.open) return "Market is closed" + (fx.reopen ? ", reopens " + fmtPKT(fx.reopen) + " PKT" : "");
    }catch(e){}
    return "";
  }

  function card(s){
    const p = s.plan, d = dist(s), ag = ageMin(s);
    const first = p && p.targets ? p.targets.filter(t => !t.estimate)[0] : null;
    let when;
    if(s.tier === "READY"){
      when = d.state === "in" ? '<b class="pos">NOW</b>: all checks passed and price is inside the zone.' : "All checks passed, but " + esc(d.text) + ". Re-checking.";
    } else if(s.tier === "NEAR"){
      when = d.state === "in" ? "Price is in the zone: waiting for M15 and M5 to confirm." : "Waiting: " + esc(d.text) + ".";
    } else {
      when = "Building: " + esc((s.need || []).slice(-1)[0] || "");
    }
    const cn = closedNote(s.symbol), sh = sessionHint();
    const delay = s.tier === "READY" ? ' style="animation-delay:-' + ((Date.now() % 1600) / 1000).toFixed(2) + 's"' : "";
    return '<div class="rcard ' + s.tier + '" data-sym="' + esc(s.symbol) + '"' + delay + '>' +
      '<div class="rt"><span><b class="' + (s.direction === "BUY" ? "pos" : "neg") + '">' + esc(s.direction) + '</b> <b>' + esc(s.symbol) + '</b> <span class="mut">' + esc(s.grade || "") + ' ' + (s.score != null && !s.demo ? s.score : "") + '</span></span>' +
      '<span class="rb ' + s.tier + '">' + (s.demo ? "DEMO" : s.tier === "READY" ? "READY NOW" : s.tier) + '</span></div>' +
      (p ? '<div><span class="k">Where:</span> entry <b>' + f(s, p.entry) + '</b>' + (p.zone ? ' (zone ' + f(s, p.zone.bottom) + ' to ' + f(s, p.zone.top) + ', ' + esc(p.zone.tf) + ')' : '') + '</div>' +
        '<div><span class="k">Stop</span> ' + f(s, p.stop) + (first ? ' &middot; <span class="k">TP1</span> ' + f(s, first.level) + ' (' + first.r.toFixed(1) + 'R)' : '') + '</div>' : '') +
      '<div><span class="k">When:</span> ' + when + '</div>' +
      (cn ? '<div class="warn">' + esc(cn) + '</div>' : (sh ? '<div class="rs">' + esc(sh) + '</div>' : '')) +
      '<div class="rs">checked ' + agoText(ag) + (s.tier === "READY" && !s.demo ? ' &middot; check the news, then place any trade yourself in MT5' : '') + '</div></div>';
  }

  function items(){
    return rows.filter(r => r.summary && TIER_ORDER[r.summary.tier] !== undefined).map(r => r.summary)
      .sort((a, b) => TIER_ORDER[a.tier] - TIER_ORDER[b.tier] || dist(a).key - dist(b).key);
  }

  function renderStrip(){
    const list = items(), total = rows.length, checked = rows.filter(r => r.summary).length;
    let h = '<div class="rlabel">RADAR<br><span class="mut" style="letter-spacing:0;font-weight:400">' + checked + '/' + total + ' checked</span></div>';
    if(!ok) h += '<div class="mut" style="align-self:center;font-size:12px">Radar is starting or not reachable...</div>';
    else if(!list.length) h += '<div class="mut" style="align-self:center;font-size:13px">' + (checked < total ? "Scanning the watchlist..." : "No setup is ready or close right now. That is normal: the radar keeps checking in the background.") + '</div>';
    else list.slice(0, 6).forEach(s => { h += card(s); });
    if(list.length > 6) h += '<div class="mut" style="align-self:center;font-size:12px;flex:none">+' + (list.length - 6) + ' more in the Radar tab</div>';
    if(h !== lastHtml){ strip.innerHTML = h; lastHtml = h; }
  }

  function renderTab(){
    if(!tabEl || tabEl.style.display === "none") return;
    const badge = s => !s ? '<span class="mut">waiting</span>' : s.tier === "IDLE" ? '<span class="mut">idle</span>' : '<span class="rb ' + s.tier + '">' + s.tier + '</span>';
    const sorted = rows.slice().sort((a, b) => {
      const ta = a.summary && TIER_ORDER[a.summary.tier] !== undefined ? TIER_ORDER[a.summary.tier] : 9;
      const tb = b.summary && TIER_ORDER[b.summary.tier] !== undefined ? TIER_ORDER[b.summary.tier] : 9;
      return ta - tb;
    });
    let h = '<b>MARKET RADAR</b> <span class="chip">checks the whole watchlist in the background</span>' +
      '<div class="rec" style="margin-top:6px"><b class="pos">READY</b>: all checks passed now (check the news, then place any trade yourself). <b class="warn">NEAR</b>: the direction is set, but price is not at the entry zone yet or M15 and M5 have not confirmed. <b>WATCH</b>: building, not close. idle: nothing to do. Markets close to a setup are re-checked more often. It uses the same rules as the Analyze button, which backtests showed have no proven edge.</div>' +
      '<table style="margin-top:8px"><thead><tr><th>Market</th><th>State</th><th>Side</th><th>Score</th><th>Where price is now</th><th>Checked</th><th>Note</th></tr></thead><tbody>';
    sorted.forEach(r => {
      const s = r.summary;
      let where = "", note = "";
      if(s){
        if(s.tier !== "IDLE") where = esc(dist(s).text);
        note = s.tier === "IDLE" ? s.idle_reason : (s.need || []).join("; ");
      } else if(r.error){ note = r.error; }
      h += '<tr data-sym="' + esc(r.symbol) + '" style="cursor:pointer"><td><b>' + esc(r.symbol) + '</b></td><td>' + badge(s) + '</td><td class="' + (s && s.direction === "BUY" ? "pos" : s && s.direction === "SELL" ? "neg" : "mut") + '">' + (s && s.direction ? esc(s.direction) : "-") + '</td><td>' + (s && s.score != null ? s.score : "-") + '</td><td>' + where + '</td><td class="mut">' + (s ? agoText(ageMin(s)) : "-") + '</td><td class="mut">' + esc(note || "") + '</td></tr>';
    });
    h += '</tbody></table><h3>Recent changes (since the dashboard started)</h3>';
    h += events.length ? events.slice(0, 15).map(e => '<div class="sigrow"><span><b class="' + (e.direction === "BUY" ? "pos" : "neg") + '">' + esc(e.direction) + '</b> ' + esc(e.symbol) + ' became <b>' + esc(e.tier) + '</b> (score ' + esc(String(e.score)) + ')</span><span class="mut">' + new Date(e.time).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hour12: false}) + '</span></div>').join("") : '<div class="mut" style="font-size:12px">Nothing has come close yet.</div>';
    tabEl.innerHTML = h;
  }

  // ---------- clicking a card or a row selects that symbol ----------
  function selectSym(sym){
    const sel = $("symsel");
    if(!sel) return;
    sel.value = sym;
    sel.dispatchEvent(new Event("change"));
  }
  strip.addEventListener("click", e => { const c = e.target.closest("[data-sym]"); if(c) selectSym(c.dataset.sym); });
  if(tabEl) tabEl.addEventListener("click", e => { const c = e.target.closest("tr[data-sym]"); if(c) selectSym(c.dataset.sym); });

  // ---------- new READY alert ----------
  function beep(){
    try{
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      const o = ac.createOscillator(), g = ac.createGain();
      o.frequency.value = 990; g.gain.value = 0.06;
      o.connect(g); g.connect(ac.destination);
      o.start();
      setTimeout(() => { o.stop(); ac.close(); }, 500);
    }catch(e){}
  }
  function checkReady(){
    const keys = rows.filter(r => r.summary && r.summary.tier === "READY" && !r.summary.demo).map(r => r.symbol + ":" + r.summary.direction);
    if(seenReady === null){ seenReady = keys; return; }
    const fresh = keys.filter(k => seenReady.indexOf(k) < 0);
    seenReady = keys;
    if(!fresh.length) return;
    let el = $("rtoast");
    if(!el){ el = document.createElement("div"); el.id = "rtoast"; document.body.appendChild(el); }
    el.innerHTML = '<b>RADAR: READY NOW</b><br>' + fresh.map(k => esc(k.replace(":", " "))).join("<br>") +
      '<br><span class="mut">The checklist passed. Check the news, then place any trade yourself. It is not a prediction.</span><br><button id="rtoast_x">Dismiss</button>';
    $("rtoast_x").onclick = () => { el.remove(); document.title = BASE_TITLE; };
    document.title = "(READY) " + BASE_TITLE;
    beep();
  }

  // ---------- auto-analyze ----------
  const prevAnalyze = analyze;
  analyze = function(sym){ manualAt = Date.now(); return prevAnalyze(sym); };
  const prevRender = renderAnalysis;
  renderAnalysis = function(r){ prevRender(r); if(r && r.symbol === curSymbol()) shownT = Date.now() / 1000; };

  async function onSymbolChange(){
    const s = curSymbol();
    if(!s || !auto() || autoBusy) return;
    if(Date.now() - manualAt < 3000) return;
    autoBusy = true;
    shownT = 0;
    try{
      const res = await fetch("/api/radar?focus=" + encodeURIComponent(s) + "&since=0");
      const j = await res.json();
      if(s !== curSymbol()) return;
      const row = (j.rows || []).find(r => r.symbol === s);
      const age = row && row.analyzed ? j.now - row.analyzed : null;
      if(j.focus && age != null && age < 300) renderAnalysis(j.focus);
      else analyze(s);
    }catch(e){
      analyze(s);
    }finally{ autoBusy = false; }
  }

  function demoRows(){
    const mk = (sym, tier, dir, dg, price, entry, stop, zone, inz, tg, need) => ({symbol: sym, analyzed: Date.now() / 1000, summary: {
      demo: true, symbol: sym, tier: tier, direction: dir, decision: dir + " SETUP", grade: "not real", score: null, digits: dg, price: price,
      analyzed_at: new Date().toISOString(), atr_h1: price * 0.002, need: need,
      plan: {entry: entry, stop: stop, zone: zone, in_zone: inz, targets: tg}}});
    return [
      mk("XAUUSD", "READY", "SELL", 2, 3600, 3600, 3612, {tf: "H1", bottom: 3598, top: 3602}, true, [{name: "Prev day low", level: 3576, r: 2, estimate: false}], []),
      mk("EURUSD", "NEAR", "BUY", 5, 1.0900, 1.0850, 1.0820, {tf: "M15", bottom: 1.0846, top: 1.0856}, false, [{name: "Prev day high", level: 1.0930, r: 2.7, estimate: false}], ["price to reach the entry zone", "M15 and M5 to confirm"])
    ];
  }

  async function poll(){
    try{
      const sym = curSymbol();
      const res = await fetch("/api/radar?focus=" + encodeURIComponent(sym) + "&since=" + (auto() ? shownT : 1e12));
      const j = await res.json();
      if(!res.ok) throw new Error(j.error || "error");
      rows = j.rows || [];
      events = j.events || [];
      if(DEMO) rows = demoRows().concat(rows);
      ok = true;
      if(j.focus && auto() && j.focus.symbol === curSymbol()) renderAnalysis(j.focus);
      checkReady();
      renderTab();
    }catch(e){ ok = false; }
  }

  setInterval(() => {
    const s = curSymbol();
    if(s && s !== lastSym){ lastSym = s; onSymbolChange(); }
    renderStrip();
  }, 1000);
  setInterval(poll, 3000);
  poll();
})();
