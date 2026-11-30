(function(){
  "use strict";
  const D = window.DESK, $ = D.$, esc = D.esc;
  const TZ = "Asia/Karachi";
  const CATS = [["All", "All"], ["forex", "Forex"], ["metal", "Metals"], ["commodity", "Commodities"], ["crypto", "Crypto"], ["custom", "Custom"]];
  const TFS = ["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"];
  const KNOWN = ["forex", "metal", "commodity", "crypto"];
  const catKey = c => KNOWN.indexOf(c) >= 0 ? c : "custom";
  const LV = {"CLEAR": "pos", "WARN": "warn", "BLOCK": "neg", "NOT VERIFIED": "warn"};
  const NAMES = {structure: "H1 structure", htf: "higher timeframes", liquidity: "liquidity and targets", entry: "entry zone", confirmation: "M15/M5 confirmation", session: "session", rr: "risk-to-reward", news: "news"};
  const PKO = {timeZone: TZ, weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false};
  const pk = iso => iso ? new Date(iso).toLocaleString("en-GB", PKO) : "-";
  const hm = iso => iso ? new Date(iso).toLocaleTimeString("en-GB", {timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false}) : "-";
  const dur = ms => { const m = Math.max(0, Math.floor(ms / 60000)), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60), mi = m % 60; return (d ? d + "d " : "") + ((h || d) ? h + "h " : "") + mi + "m"; };
  const age = s => s < 60 ? Math.round(s) + "s" : s < 3600 ? Math.round(s / 60) + "m" : s < 86400 ? Math.round(s / 3600) + "h" : Math.round(s / 86400) + "d";
  const relT = iso => { const m = (new Date(iso) - Date.now()) / 60000, a = Math.abs(m); const t = a < 60 ? Math.round(a) + " min" : a < 1440 ? (a / 60).toFixed(1) + " h" : (a / 1440).toFixed(1) + " d"; return m >= 0 ? "in " + t : t + " ago"; };
  const impCls = i => i === "High" ? "neg" : i === "Medium" ? "warn" : "mut";
  const bc = b => String(b).indexOf("Bull") === 0 ? "pos" : String(b).indexOf("Bear") === 0 ? "neg" : "mut";
  const arrow = b => String(b).indexOf("Bull") === 0 ? '<span class="pos">&#9650;</span>' : String(b).indexOf("Bear") === 0 ? '<span class="neg">&#9660;</span>' : '<span class="mut">&#8594;</span>';
  const pillCls = s => String(s || "none").replace(/ /g, "");
  const pill = (s, txt) => '<span class="pill ' + pillCls(s) + '">' + esc(txt || s || "-") + '</span>';

  D.stateOfSummary = s => { if(!s) return null; if(s.tier === "READY" || s.tier === "NEAR" || s.tier === "WATCH") return s.tier; return String(s.idle_reason || "").indexOf("DATA ERROR") === 0 ? "DATA ERROR" : "NO TRADE"; };
  D.stateOf = r => { if(!r) return null; if(r.state) return r.state; const dec = String(r.decision || ""); return dec.indexOf("SETUP") >= 0 ? "READY" : dec.indexOf("WAIT") === 0 ? "NEAR" : "NO TRADE"; };

  function why(r){
    const st = r.struct || {}, dir = r.direction, state = D.stateOf(r), p = r.plan, comps = r.components || [], d1 = st.D1 || {bias: "-"}, h4 = st.H4 || {bias: "-"};
    if(state === "DATA ERROR") return "Data problem: " + ((r.data_errors || [])[0] || "essential data is missing") + ". No decision is made.";
    if(!dir) return "Daily is " + d1.bias + " and 4H is " + h4.bias + ": both must point the same way before any entry is considered.";
    if(state === "NO TRADE"){
      if((r.blockers || []).length) return r.blockers[0] + ".";
      const weak = comps.filter(c => c.key !== "news" && c.max).map(c => ({k: c.key, v: c.points / c.max})).sort((a, b) => a.v - b.v).slice(0, 2).map(x => NAMES[x.k]);
      return "Score " + r.score + " is below the 70 minimum. Weakest checks: " + weak.join(" and ") + ".";
    }
    if(state === "WATCH") return "Direction is " + dir + ", but the setup is not close yet (score " + r.score + " of 100, needs 70).";
    if(state === "NEAR"){
      const miss = [];
      if(p && !p.in_zone) miss.push("price is not inside the entry zone");
      const cf = comps.find(c => c.key === "confirmation");
      if(cf && cf.points < 0.5 * cf.max) miss.push("M15 and M5 have not confirmed");
      if(!miss.length) miss.push("the final checks are not complete");
      return dir + " direction is set (D1 and H4 both " + d1.bias + "), but " + miss.join(" and ") + ". Do not enter yet.";
    }
    const z = p && p.zone, real = p ? p.targets.filter(t => String(t[0]).indexOf("estimate") < 0) : [], risk = p ? Math.abs(p.entry - p.stop) || 1 : 1;
    return dir + " because D1 and H4 are both " + d1.bias + ", price is inside the " + (z ? z.tf + " fair value gap " + D.num(z.bottom, r.digits) + " to " + D.num(z.top, r.digits) : "entry zone") + ", M15 and M5 confirm, and the nearest real target pays " + (real.length ? (Math.abs(real[0][1] - p.entry) / risk).toFixed(2) : "-") + "R.";
  }
  D.why = why;
  function gauge(score, state){
    const R = 24, C = 2 * Math.PI * R, v = score == null ? 0 : Math.max(0, Math.min(100, score));
    const col = state === "READY" ? "#20C997" : state === "NEAR" ? "#F4B942" : state === "WATCH" ? "#35BDF2" : "#94A3B8";
    return '<svg viewBox="0 0 60 60" width="60" height="60"><circle cx="30" cy="30" r="' + R + '" fill="none" stroke="#263750" stroke-width="5"/><circle cx="30" cy="30" r="' + R + '" fill="none" stroke="' + col + '" stroke-width="5" stroke-linecap="round" stroke-dasharray="' + (C * v / 100).toFixed(1) + ' ' + C.toFixed(1) + '" transform="rotate(-90 30 30)"/><text x="30" y="35" text-anchor="middle" font-size="15" font-weight="700" fill="#E8EEF8">' + (score == null ? "-" : Math.round(score)) + '</text></svg>';
  }

  // ---------- clocks and chips ----------
  const CLK = [["PAK", "Asia/Karachi"], ["UTC", "UTC"], ["LON", "Europe/London"], ["NY", "America/New_York"], ["TYO", "Asia/Tokyo"]];
  function renderClocks(){
    const now = new Date();
    D.setHtml($("clocks"), CLK.map(c => '<div class="clk"><span>' + c[0] + '</span><b>' + now.toLocaleTimeString("en-GB", c[0] === "PAK" ? {timeZone: c[1], hour12: false} : {timeZone: c[1], hour: "2-digit", minute: "2-digit", hour12: false}) + '</b></div>').join("") + '<div class="clk"><span>' + now.toLocaleDateString("en-GB", {timeZone: TZ, weekday: "short", day: "2-digit", month: "short"}) + '</span></div>');
  }
  function renderChips(){
    const m = D.status && D.status.mt5, el = $("chip_mt5");
    if(!m){ el.className = "chip"; el.textContent = "MT5: checking..."; }
    else if(m.connected && D.connected){ el.className = "chip ok"; el.textContent = "MT5: " + (m.demo ? "demo " : "") + "connected"; el.title = (m.server || "") + (m.currency ? " · " + m.currency : ""); }
    else { el.className = "chip bad"; el.textContent = "MT5: not connected"; }
    const t = D.ticks[D.sym], c = $("chip_data");
    let cls = "chip", txt = "Data: waiting...";
    if(D.lastResp && Date.now() - D.lastResp > 5000){ cls = "chip bad"; txt = "Data: the dashboard server is not responding"; }
    else if(D.busy){ cls = "chip warn"; txt = "Data: updating (analysis running)"; }
    else if(t){
      if(t.age_s > 10800){ txt = "Data: market closed, last price " + age(t.age_s) + " ago"; }
      else if(t.age_s > 30){ cls = "chip warn"; txt = "Data: quiet, last price " + age(t.age_s) + " ago"; }
      else { cls = "chip ok"; txt = "Data: live"; }
    }
    c.className = cls; c.textContent = txt; c.title = D.lastResp ? "updated " + new Date(D.lastResp).toLocaleTimeString("en-GB", {timeZone: TZ, hour12: false}) : "";
  }

  // ---------- selection bar ----------
  const opt = s => '<option value="' + esc(s.name) + '">' + esc(s.name + (s.desc ? " · " + s.desc.slice(0, 36) : "")) + '</option>';
  function buildCats(){ $("cats").innerHTML = CATS.map(c => '<button data-cat="' + c[0] + '" class="' + (D.cat === c[0] ? "on" : "") + '">' + c[1] + '</button>').join(""); }
  function buildTfs(){ $("tfs").innerHTML = TFS.map(t => '<button data-tf="' + t + '" class="' + (D.tf === t ? "on" : "") + '">' + t + '</button>').join(""); }
  function buildSymSel(){
    const f = ($("symfilter").value || "").trim().toUpperCase();
    const match = s => !f || s.name.toUpperCase().indexOf(f) >= 0 || (s.desc || "").toUpperCase().indexOf(f) >= 0;
    const inCat = n => D.cat === "All" || catKey(D.catOf(n)) === D.cat;
    let html = "";
    const mine = D.symbols.filter(s => D.wl.indexOf(s.name) >= 0 && inCat(s.name) && match(s));
    if(mine.length) html += '<optgroup label="My watchlist">' + mine.map(opt).join("") + '</optgroup>';
    const groups = {};
    D.symbols.forEach(s => { if(match(s)){ (groups[s.group] = groups[s.group] || []).push(s); } });
    Object.keys(groups).sort().forEach(g => { html += '<optgroup label="' + esc(g) + '">' + groups[g].map(opt).join("") + '</optgroup>'; });
    $("symsel").innerHTML = html || '<option value="">no match</option>';
    if(D.sym) $("symsel").value = D.sym;
  }
  $("cats").onclick = e => { const b = e.target.closest("button[data-cat]"); if(b){ D.cat = b.dataset.cat; D.store.set("cat", D.cat); buildCats(); buildSymSel(); renderWatch(); } };
  $("tfs").onclick = e => { const b = e.target.closest("button[data-tf]"); if(b){ D.setTf(b.dataset.tf); buildTfs(); } };
  $("symsel").onchange = e => { if(e.target.value) D.select(e.target.value); };
  $("symfilter").oninput = buildSymSel;
  $("symfilter").onkeydown = e => { if(e.key === "Enter"){ const o = $("symsel").options[0]; if(o && o.value){ $("symsel").value = o.value; D.select(o.value); } } };
  $("btn_analyze").onclick = () => { if(D.sym) D.loadAnalysis(D.sym, true); };
  $("auto").onchange = e => { D.store.set("auto", e.target.checked); if(e.target.checked && D.sym) D.loadAnalysis(D.sym, false); };
  $("btn_add").onclick = async () => {
    if(!D.sym) return;
    try{ await D.addWatch(D.sym); $("selmsg").textContent = D.sym + " is in your watchlist."; }catch(e){ $("selmsg").textContent = e.message; }
  };

  // ---------- watchlist (cells are updated in place so clicks always work) ----------
  let wlKey = "";
  function renderWatch(){
    const list = D.rows.filter(r => r.category !== "other" && (D.cat === "All" || catKey(r.category) === D.cat));
    const key = D.cat + "|" + list.map(r => r.symbol).join(","), body = $("wlbody");
    if(key !== wlKey){
      wlKey = key;
      body.innerHTML = list.map(r => '<tr data-sym="' + esc(r.symbol) + '"><td><b>' + esc(r.symbol) + '</b></td><td class="r" data-f="price">-</td><td class="r" data-f="chg">-</td><td class="r" data-f="spr">-</td><td data-f="sig">-</td><td class="x" data-rm="' + esc(r.symbol) + '" title="Remove">&times;</td></tr>').join("") || '<tr><td colspan="6" class="mut">No symbols in this category. Use "+ Add to watchlist".</td></tr>';
    }
    body.querySelectorAll("tr[data-sym]").forEach(tr => {
      const s = tr.dataset.sym, t = D.ticks[s], row = D.rows.find(x => x.symbol === s), st = row ? D.stateOfSummary(row.summary) : null;
      tr.classList.toggle("sel", s === D.sym);
      const set = (f, h) => { const el = tr.querySelector('[data-f="' + f + '"]'); if(el && el._h !== h){ el.innerHTML = h; el._h = h; } };
      if(t){
        const ch = t.change_pct, sp = t.ask - t.bid;
        set("price", D.num(t.bid, t.digits) + (t.age_s > 600 ? '<span class="mut sm" title="market closed"> &#9679;</span>' : ""));
        set("chg", ch == null ? "-" : '<span class="' + (ch >= 0 ? "pos" : "neg") + '">' + (ch >= 0 ? "+" : "") + ch.toFixed(2) + '%</span>');
        set("spr", sp > 0 ? D.num(sp, t.digits) : '<span class="mut" title="The demo feed shows no spread for this symbol">0</span>');
      }
      const dir = row && row.summary && row.summary.direction;
      set("sig", st ? pill(st, st === "DATA ERROR" ? "ERROR" : st) + ((st === "READY" || st === "NEAR" || st === "WATCH") && dir ? ' <span class="' + (dir === "BUY" ? "pos" : "neg") + '">' + (dir === "BUY" ? "&#9650;" : "&#9660;") + '</span>' : "") : '<span class="mut">&mdash;</span>');
    });
  }
  $("wlbody").onclick = e => {
    const rm = e.target.closest("[data-rm]");
    if(rm){ if(confirm("Remove " + rm.dataset.rm + " from your watchlist?")) D.removeWatch(rm.dataset.rm); return; }
    const tr = e.target.closest("tr[data-sym]");
    if(tr) D.select(tr.dataset.sym);
  };

  // ---------- instrument strip and decision ----------
  function renderStrip(){
    const sym = D.sym, el = $("sinfo");
    if(!sym){ D.setHtml(el, ""); return; }
    const t = D.ticks[sym], r = D.analysis[sym], meta = D.symbols.find(s => s.name === sym) || {}, d = t ? t.digits : (r ? r.digits : 2);
    let h = '<div class="sname"><b>' + esc(sym) + '</b> <span class="mut">' + esc(meta.desc || "") + '</span></div>';
    if(t){
      const sp = t.ask - t.bid, ch = t.change_pct;
      h += '<div class="sprice">' + D.num(t.bid, d) + ' <span class="sch ' + (ch == null ? "mut" : ch >= 0 ? "pos" : "neg") + '">' + (ch == null ? "" : (ch >= 0 ? "+" : "") + ch.toFixed(2) + "% today") + '</span></div>' +
        '<div class="mut sbas">Bid ' + D.num(t.bid, d) + ' &middot; Ask ' + D.num(t.ask, d) + ' &middot; Spread ' + (sp > 0 ? D.num(sp, d) : "0 (demo feed)") + ' &middot; ' + (t.age_s > 10800 ? "market closed, last price " + age(t.age_s) + " ago" : "price " + age(t.age_s) + " old") + '</div>';
    } else h += '<div class="mut">Waiting for the first price...</div>';
    D.setHtml(el, h);
  }
  function renderDecision(){
    const el = $("decision"), r = D.analysis[D.sym];
    if(!D.sym){ D.setHtml(el, ""); return; }
    if(!r){
      const busy = D.analyzing[D.sym];
      D.setHtml(el, '<div class="dbox">' + pill(null, busy ? "ANALYSING..." : "NOT ANALYSED") + '<div class="mut df">' + (busy ? "Running the full analysis (10 to 30 seconds)." : "Press Analyze, or turn on Auto-scan.") + '</div></div>');
      return;
    }
    const st = D.stateOf(r), s = r.struct || {};
    const bias = tf => s[tf] ? '<span class="' + bc(s[tf].bias) + '">' + esc(s[tf].bias) + '</span>' : "-";
    D.setHtml(el, '<div class="dbox"><div class="dl"><div class="mut sm">TRADE DECISION</div>' + pill(st) + '</div><div class="dg">' + gauge(r.score, st) + '<div class="mut sm">Setup score</div></div><div class="df"><div><span class="mut">HTF bias (D1):</span> ' + bias("D1") + ' &nbsp; <span class="mut">Intraday (H4):</span> ' + bias("H4") + '</div><div class="why"><span class="mut">Main reason:</span> ' + esc(why(r)) + '</div><div class="mut sm">Analysed ' + hm(r.now) + ' PKT' + (D.analyzing[D.sym] ? " &middot; updating..." : "") + '</div></div></div>');
  }

  // ---------- session timeline (daylight-saving aware) ----------
  let sessCfg = {tz: TZ, sessions: {"Asian": {tz: "Asia/Tokyo", start: "09:00", end: "18:00"}, "London": {tz: "Europe/London", start: "08:00", end: "17:00"}, "New York": {tz: "America/New_York", start: "08:00", end: "17:00"}}};
  fetch("/api/session-config").then(r => r.json()).then(j => { if(j && j.sessions){ sessCfg.sessions = j.sessions; if(j.display_timezone) sessCfg.tz = j.display_timezone; } }).catch(() => {});
  const SC = {"Asian": "#B38CF2", "London": "#20C997", "New York": "#F4B942", "Overlap": "#F472B6"};
  function parts(ms, tz){
    const f = new Intl.DateTimeFormat("en-GB", {timeZone: tz, hourCycle: "h23", weekday: "short", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit"});
    const o = {};
    f.formatToParts(new Date(ms)).forEach(p => { o[p.type] = p.value; });
    return o;
  }
  function offMin(ms, tz){ const p = parts(ms, tz); return (Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second) - Math.floor(ms / 1000) * 1000) / 60000; }
  function localToMs(y, mo, d, h, mi, tz){ const g = Date.UTC(y, mo - 1, d, h, mi); let ms = g - offMin(g, tz) * 60000; ms = g - offMin(ms, tz) * 60000; return ms; }
  function minOfDay(ms, tz){ const p = parts(ms, tz); return (+p.hour) * 60 + (+p.minute) + (+p.second) / 60; }
  function windows(now){
    const out = {};
    Object.keys(sessCfg.sessions).forEach(name => {
      const s = sessCfg.sessions[name];
      let p = parts(now, s.tz), off = 0;
      while((p.weekday === "Sat" || p.weekday === "Sun") && off < 3){ off += 1; p = parts(now + off * 86400000, s.tz); }
      const a = s.start.split(":").map(Number), b = s.end.split(":").map(Number);
      out[name] = {s: localToMs(+p.year, +p.month, +p.day, a[0], a[1], s.tz), e: localToMs(+p.year, +p.month, +p.day, b[0], b[1], s.tz)};
    });
    const L = out["London"], N = out["New York"];
    out["Overlap"] = (L && N && Math.max(L.s, N.s) < Math.min(L.e, N.e)) ? {s: Math.max(L.s, N.s), e: Math.min(L.e, N.e)} : null;
    return out;
  }
  function renderTimeline(){
    const now = Date.now(), W = windows(now), pct = m => (m / 1440 * 100).toFixed(2);
    let h = "";
    ["Asian", "London", "New York", "Overlap"].forEach(n => {
      let segs = "";
      const w = W[n];
      if(w){
        const a = minOfDay(w.s, sessCfg.tz), b = minOfDay(w.e, sessCfg.tz), act = now >= w.s && now < w.e;
        const seg = (x, y) => '<i style="left:' + pct(x) + '%;width:' + pct(y - x) + '%;background:' + SC[n] + ';opacity:' + (act ? 1 : 0.4) + '"></i>';
        segs = b >= a ? seg(a, b) : seg(a, 1440) + seg(0, b);
      }
      h += '<div class="trk"><span>' + (n === "Overlap" ? "Overlap" : n) + '</span><div class="bar">' + segs + '</div></div>';
    });
    const nowm = minOfDay(now, sessCfg.tz);
    h += '<div class="trk"><span></span><div class="bar ax">' + [0, 6, 12, 18].map(x => '<span style="left:' + pct(x * 60) + '%">' + (x < 10 ? "0" : "") + x + '</span>').join("") + '<span style="left:100%">24</span><b style="left:' + pct(nowm) + '%"></b></div></div>';
    const ss = D.sess && D.sess.sessions;
    let cur = "none open", next = "";
    if(ss){
      const on = ["Asian", "London", "New York"].filter(n => ss[n] && ss[n].active);
      if(ss["Overlap"] && ss["Overlap"].active) cur = "London + New York overlap (usually the busiest hours)";
      else if(on.length) cur = on.join(" + ");
      const nx = ["Asian", "London", "New York"].filter(n => ss[n] && !ss[n].active && ss[n].start).map(n => ({n: n, t: new Date(ss[n].start)})).sort((a, b) => a.t - b.t)[0];
      if(nx) next = nx.n + " opens " + pk(nx.t.toISOString()) + " PKT (in " + dur(nx.t - Date.now()) + ")";
    }
    h += '<div class="sm" style="margin-top:4px"><span class="mut">Current session:</span> ' + esc(cur) + '</div>' + (next ? '<div class="sm"><span class="mut">Next:</span> ' + esc(next) + '</div>' : '') + '<div class="sm mut tlnote">Crypto trades 24/7. Forex and metals follow the weekly schedule and their own broker breaks.</div>';
    D.setHtml($("tl"), h);
  }

  // ---------- calendar (left) and fundamentals summary (right) ----------
  function renderCal(){
    const n = D.news[D.sym], el = $("calbody");
    if(!n){ D.setHtml(el, '<div class="mut sm">Loading...</div>'); return; }
    const ev = (n.events || []).filter(e => e.impact !== "Low").slice(0, 3);
    D.setHtml(el, ev.length ? ev.map(e => '<div class="row2"><span>' + hm(e.time) + ' <span class="mut">' + esc(e.currency) + '</span> ' + esc(e.title) + '</span><span class="' + impCls(e.impact) + '">' + esc(e.impact) + '</span></div>').join("") + '<div class="mut sm" style="margin-top:3px">Times in Pakistan time. Source: ' + esc(ev[0].trust) + ' calendar feed.</div>' : '<div class="mut sm">No medium or high-impact events for ' + esc((n.currencies || []).join("/")) + ' in the calendar feed.</div>');
  }
  function renderFund(){
    const el = $("fcard"), n = D.news[D.sym];
    if(!D.sym) return;
    if(!n){ D.setHtml(el, '<h2>Fundamental intelligence</h2><div class="mut">Loading...</div>'); return; }
    const r = n.risk, lv = LV[r.level] || "mut", ev = (n.events || []).find(e => e.impact === "High" || e.impact === "Medium") || (n.events || [])[0];
    let h = '<h2>Fundamental intelligence <span class="chip">' + esc(n.symbol) + ' &middot; ' + esc((n.currencies || []).join("/")) + '</span></h2>';
    h += '<div class="kv"><span>Fundamental bias</span><span class="warn">NOT VERIFIED</span></div><div class="mut sm">' + esc(n.bias.text) + '</div>';
    h += '<div class="kv" style="margin-top:6px"><span>News risk</span><span class="' + lv + '">' + esc(r.level) + '</span></div><div class="sm">' + esc(r.text) + '</div>';
    h += '<h3>Next important event</h3>';
    h += ev ? '<div><b>' + esc(ev.title) + '</b> <span class="chip">' + esc(ev.currency) + '</span> <span class="' + impCls(ev.impact) + '">' + esc(ev.impact) + '</span></div><div class="mut sm">' + pk(ev.time) + ' PKT &middot; ' + relT(ev.time) + ' &middot; forecast ' + esc(ev.forecast || "-") + ' &middot; previous ' + esc(ev.previous || "-") + ' &middot; source: ' + esc(ev.trust) + '</div>' : '<div class="mut sm">None in the calendar feed for these currencies.</div>';
    h += '<h3>Latest official statements</h3>';
    const hs = (n.headlines || []).slice(0, 3);
    h += hs.length ? hs.map(x => { const u = /^https?:\/\//i.test(x.url || "") ? x.url : ""; return '<div class="row2" style="align-items:flex-start"><span>' + (u ? '<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' + esc(x.title) + '</a>' : esc(x.title)) + '<div class="mut sm">' + esc(x.source_name) + '</div></span><span class="mut sm" style="white-space:nowrap">' + (x.published ? pk(x.published) : "-") + '</span></div>'; }).join("") : '<div class="mut sm">No official feed is connected for ' + esc((n.currencies || []).join("/")) + ' (NOT VERIFIED).</div>';
    const okN = (n.sources || []).filter(s => s.ok === true).length;
    h += '<div class="mut sm" style="margin-top:8px">Data freshness: ' + okN + ' of ' + (n.sources || []).length + ' sources readable' + (r.checked_at ? ' &middot; calendar last read ' + hm(r.checked_at) + ' PKT' : '') + '. Full details in the Fundamentals tab.</div>';
    D.setHtml(el, h);
  }

  // ---------- trade plan ----------
  const emptyTable = () => '<table class="ptab"><thead><tr><th>Entry</th><th>SL</th><th>TP1</th><th>TP2</th><th>TP3</th><th>R:R</th></tr></thead><tbody><tr><td>&mdash;</td><td>&mdash;</td><td>&mdash;</td><td>&mdash;</td><td>&mdash;</td><td>&mdash;</td></tr></tbody></table>';
  function renderPlan(){
    const el = $("plan"), r = D.analysis[D.sym];
    if(!D.sym) return;
    if(!r){ D.setHtml(el, '<h2>Trade plan <span class="chip">' + esc(D.sym) + '</span></h2><div class="mut">Press Analyze (or turn on Auto-scan) to see the plan.</div>' + emptyTable()); return; }
    const d = r.digits, f = v => D.num(v, d), st = D.stateOf(r), p = r.plan;
    let h = '<h2>Trade plan <span class="chip">' + esc(r.symbol) + '</span> ' + pill(st) + '</h2>';
    if(!p || st === "NO TRADE" || st === "DATA ERROR"){
      h += '<div class="notkt">' + (st === "DATA ERROR" ? "DATA ERROR" : "NO TRADE") + ' &mdash; NO TICKET</div><div class="mut">Reason: ' + esc(why(r)) + '</div>' + emptyTable();
    } else {
      const risk = Math.abs(p.entry - p.stop) || 1, rr = t => (Math.abs(t - p.entry) / risk).toFixed(2), tg = p.targets, s = p.size;
      const cell = i => tg[i] ? f(tg[i][1]) : "&mdash;";
      h += '<table class="ptab"><thead><tr><th>Entry</th><th>SL</th><th>TP1</th><th>TP2</th><th>TP3</th><th>R:R</th></tr></thead><tbody><tr><td>' + f(p.entry) + '</td><td class="neg">' + f(p.stop) + '</td><td class="pos">' + cell(0) + '</td><td class="pos">' + cell(1) + '</td><td class="pos">' + cell(2) + '</td><td>' + (p.rr != null ? Number(p.rr).toFixed(2) : "-") + '</td></tr></tbody></table>';
      h += '<div class="kv"><span>Direction</span><span class="' + (p.direction === "BUY" ? "pos" : "neg") + '"><b>' + esc(p.direction) + '</b></span></div>';
      h += '<div class="kv"><span>Entry zone</span><span>' + (p.zone ? f(p.zone.bottom) + ' to ' + f(p.zone.top) + ' (' + esc(p.zone.tf) + ' FVG)' + (p.in_zone ? ", price inside" : ", price not there yet") : "none: entry at market") + '</span></div>';
      tg.forEach((t, i) => { const est = String(t[0]).indexOf("estimate") >= 0; h += '<div class="kv"><span>TP' + (i + 1) + '</span><span>' + f(t[1]) + ' <span class="mut sm">' + esc(t[0]) + (est ? " (estimate)" : "") + ' &middot; ' + rr(t[1]) + 'R</span></span></div>'; });
      h += '<div class="kv"><span>Size and risk</span><span>' + (s && s.ok ? s.lots + " lots &middot; $" + s.risk_amount.toFixed(2) + " (" + p.risk_percent + "%)" : '<span class="warn">no safe size' + (s ? ": minimum lot would risk $" + s.risk_at_min_lot.toFixed(2) : "") + '</span>') + '</span></div>';
      h += '<div class="kv"><span>Invalidation</span><span>' + esc(r.invalid || "-") + '</span></div>';
      const reasons = (r.components || []).filter(c => c.key !== "news" && c.points > 0).sort((a, b) => b.points / b.max - a.points / a.max).slice(0, 4);
      h += '<h3>Reasons</h3>' + reasons.map(c => '<div class="sm">&#10003; <b>' + esc(NAMES[c.key] || c.label) + '</b> <span class="mut">' + esc(c.note) + '</span></div>').join("");
      const nl = r.news_status && r.news_status.level;
      h += '<div class="sm ' + (nl === "CLEAR" ? "pos" : "warn") + '" style="margin-top:6px">' + (nl && nl !== "NOT VERIFIED" ? "News: " + esc(r.news_status.text) : "News NOT verified right now: check an economic calendar yourself.") + '</div>';
      h += st === "READY" ? '<div style="margin-top:8px"><button id="btn_log" class="primary">I placed it in MT5: log it in my journal</button> <span id="logmsg" class="sm"></span></div><div class="mut sm">This page never places orders. You click Buy or Sell yourself in MT5 (demo).</div>' : '<div class="warn" style="margin-top:8px">NOT READY: do not enter yet.</div>';
    }
    D.setHtml(el, h);
  }
  $("plan").addEventListener("click", async e => {
    if(!e.target.closest("#btn_log")) return;
    const r = D.analysis[D.sym], p = r && r.plan;
    if(!p) return;
    const ses = (r.active_sessions || []).filter(x => ["Asian", "London", "New York"].indexOf(x) >= 0);
    const b = e.target.closest("#btn_log");
    b.disabled = true;
    try{
      await D.post("/api/journal/add", {symbol: r.symbol, direction: p.direction, entry: p.entry, stop: p.stop, tp1: p.targets[0] ? p.targets[0][1] : "", tp2: p.targets[1] ? p.targets[1][1] : "", tp3: p.targets[2] ? p.targets[2][1] : "",
        risk_pct: p.risk_percent, lots: (p.size && p.size.ok) ? p.size.lots : "", source: "demo_manual", session: r.overlap ? "Overlap" : (ses[0] || "Other"), setup: "desk: score " + r.score + " " + D.stateOf(r), notes: "logged from the desk"});
      const m = $("logmsg"); if(m){ m.className = "sm pos"; m.textContent = "Logged. Close it later in the classic view's Journal tab."; }
    }catch(err){ b.disabled = false; const m = $("logmsg"); if(m){ m.className = "sm neg"; m.textContent = err.message; } }
  });

  D.setHtml($("assist"), '<h2>AI trading assistant <span class="chip">not built yet</span></h2><div class="mut sm" style="line-height:1.5">The assistant arrives in the next step. It will answer only from this app\'s own data (analysis, scanner, news) and say so when it does not know. No AI service is connected today.</div><input disabled placeholder="Ask: Analyze Gold, Why NO TRADE?, ..." style="width:100%;margin-top:6px">');

  // ---------- lower tabs ----------
  const TABS = [["technical", "Technical Analysis"], ["fund", "Fundamentals"], ["scanner", "Scanner"], ["journal", "Trade Journal"], ["alerts", "Alerts"], ["trend", "Market Trend"]];
  function buildTabs(){
    $("tabs").innerHTML = TABS.map(t => '<button data-tab="' + t[0] + '" class="' + (D.tab === t[0] ? "on" : "") + '">' + t[1] + '</button>').join("");
    document.querySelectorAll("#nav button").forEach(b => b.classList.toggle("on", b.dataset.nav === D.tab));
  }
  function setTab(t){ D.tab = t; D.store.set("tab", t); buildTabs(); renderTab(); }
  $("tabs").onclick = e => { const b = e.target.closest("button[data-tab]"); if(b) setTab(b.dataset.tab); };
  $("nav").onclick = e => { const b = e.target.closest("button[data-nav]"); if(b) setTab(b.dataset.nav); };

  function renderTech(){
    const r = D.analysis[D.sym];
    if(!r) return '<div class="mut" style="padding:6px">Press Analyze (or turn on Auto-scan) to see the technical analysis for ' + esc(D.sym || "a market") + '.</div>';
    const d = r.digits, f = v => D.num(v, d), st = r.struct || {};
    const c1 = '<div class="tc"><h3>Multi-timeframe structure</h3><table class="ptab"><thead><tr><th>TF</th><th></th><th>Structure</th><th>Bias</th></tr></thead><tbody>' + ["W1", "D1", "H4", "H1", "M15", "M5"].filter(tf => st[tf]).map(tf => '<tr><td><b>' + tf + '</b></td><td>' + arrow(st[tf].bias) + '</td><td class="mut">' + esc(st[tf].pattern) + (st[tf].event && st[tf].event !== "None" ? '<div class="sm">' + esc(st[tf].event) + '</div>' : '') + '</td><td class="' + bc(st[tf].bias) + '">' + esc(st[tf].bias) + '</td></tr>').join("") + '</tbody></table></div>';
    const price = (D.ticks[r.symbol] || {}).bid || r.price, L = [];
    const addL = (n, v) => { if(v != null && !isNaN(v)) L.push({n: n, v: v}); };
    if(r.prev){
      if(r.prev.day){ addL("Yesterday high", r.prev.day.high); addL("Yesterday low", r.prev.day.low); }
      if(r.prev.week){ addL("Last week high", r.prev.week.high); addL("Last week low", r.prev.week.low); }
      if(r.prev.month){ addL("Last month high", r.prev.month.high); addL("Last month low", r.prev.month.low); }
    }
    if(st.H4){ addL("Recent high (4h)", st.H4.last_high); addL("Recent low (4h)", st.H4.last_low); }
    if(st.H1){ addL("Recent high (1h)", st.H1.last_high); addL("Recent low (1h)", st.H1.last_low); }
    const up = L.filter(x => x.v > price).sort((a, b) => a.v - b.v).slice(0, 3), dn = L.filter(x => x.v <= price).sort((a, b) => b.v - a.v).slice(0, 3);
    const lv = (arr, cls) => arr.length ? arr.map(x => '<div class="kv"><span>' + esc(x.n) + '</span><span class="' + cls + '">' + f(x.v) + '</span></div>').join("") : '<div class="mut sm">none found</div>';
    const c2 = '<div class="tc"><h3>Key levels</h3><div class="mut sm">Resistance (above price)</div>' + lv(up, "neg") + '<div class="mut sm" style="margin-top:6px">Support (below price)</div>' + lv(dn, "pos") + '</div>';
    const rsi = r.rsi_h1, rz = rsi < 30 ? "oversold zone" : rsi > 70 ? "overbought zone" : "neutral";
    const comp = k => (r.components || []).find(c => c.key === k);
    const B = [];
    B.push((r.direction ? "&#10003; " : "&bull; ") + (r.direction ? "D1 and H4 agree: " + esc(r.direction) : "D1 (" + esc((st.D1 || {}).bias) + ") and H4 (" + esc((st.H4 || {}).bias) + ") disagree"));
    if(st.H1) B.push("&bull; H1 structure: " + esc(st.H1.bias) + " (" + esc(st.H1.pattern) + ")");
    if(st.M15 && st.M5) B.push("&bull; Confirmation: M15 " + esc(st.M15.bias) + ", M5 " + esc(st.M5.bias));
    B.push("&bull; RSI(H1) " + Number(rsi).toFixed(0) + " (" + rz + ")");
    if(r.atrs && r.atrs.H1 != null) B.push("&bull; ATR(H1) " + f(r.atrs.H1));
    if(comp("liquidity")) B.push("&bull; Liquidity: " + esc(comp("liquidity").note));
    B.push("&bull; Session: " + esc((r.active_sessions || []).join(" + ") || "none open") + " &middot; " + esc(r.market_text || ""));
    const t = D.ticks[r.symbol];
    if(t) B.push("&bull; Spread: " + (t.ask - t.bid > 0 ? D.num(t.ask - t.bid, t.digits) : "0 (demo feed)"));
    B.push("&bull; News: " + esc(r.news || "-"));
    const c3 = '<div class="tc"><h3>Technical summary</h3>' + B.map(x => '<div class="sm" style="padding:2px 0">' + x + '</div>').join("") + '<div class="mut sm" style="margin-top:6px">Facts from the analysis engine, not predictions.</div></div>';
    return '<div class="tgrid">' + c1 + c2 + c3 + '</div>';
  }
  function renderFundFull(){
    const n = D.news[D.sym];
    if(!n) return '<div class="mut" style="padding:6px">Loading...</div>';
    const r = n.risk, cl = LV[r.level] || "mut";
    let h = '<div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap"><div><b>' + esc(n.symbol) + '</b> <span class="chip">' + esc((n.currencies || []).join(" / ")) + '</span></div><div class="mut sm">updated ' + hm(n.now) + ' PKT <button id="fd_upd">Update now</button></div></div>';
    h += '<div class="nbox"><b>News risk: <span class="' + cl + '">' + esc(r.level) + '</span></b><div>' + esc(r.text) + '</div>' + (r.checked_at ? '<div class="mut sm">Calendar last read ' + hm(r.checked_at) + ' PKT. Entries are blocked from ' + r.window.before + ' min before to ' + r.window.after + ' min after a high-impact event for these currencies.</div>' : '') + '</div>';
    h += '<div class="nbox"><b>Fundamental bias: <span class="warn">NOT VERIFIED</span></b><div class="mut sm">' + esc(n.bias.text) + '</div></div>';
    h += '<h3>Next events (calendar)</h3>';
    h += (n.events || []).length ? '<table class="ptab"><thead><tr><th>Time (PKT)</th><th>In</th><th>Cur</th><th>Event</th><th>Impact</th><th>Forecast</th><th>Previous</th><th>Source</th></tr></thead><tbody>' + n.events.map(e => '<tr><td>' + pk(e.time) + '</td><td class="mut">' + relT(e.time) + '</td><td>' + esc(e.currency) + '</td><td>' + esc(e.title) + '</td><td class="' + impCls(e.impact) + '">' + esc(e.impact) + '</td><td>' + esc(e.forecast || "-") + '</td><td>' + esc(e.previous || "-") + '</td><td><span class="tg ' + esc(e.trust) + '">' + esc(e.trust) + '</span></td></tr>').join("") + '</tbody></table><div class="mut sm">Forecast and previous are published expectations and past figures, not results.</div>' : '<div class="mut sm">No upcoming events for these currencies in the calendar feed.</div>';
    h += '<h3>Official communications (published, not interpreted)</h3>';
    h += (n.headlines || []).length ? n.headlines.map(x => { const u = /^https?:\/\//i.test(x.url || "") ? x.url : ""; return '<div class="row2" style="align-items:flex-start"><span>' + (u ? '<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' + esc(x.title) + '</a>' : esc(x.title)) + '<div class="mut sm">' + esc(x.source_name) + ' <span class="tg ' + esc(x.trust) + '">' + esc(x.trust) + '</span></div>' + (x.summary ? '<div class="mut sm">' + esc(x.summary.slice(0, 400)) + '</div>' : '') + '</span><span class="mut sm" style="white-space:nowrap">' + (x.published ? pk(x.published) : "-") + '</span></div>'; }).join("") : '<div class="mut sm">No official feed is connected for ' + esc((n.currencies || []).join("/")) + ', or the feeds could not be read. NOT VERIFIED.</div>';
    h += '<h3>What drives ' + esc(n.symbol) + '</h3>' + (n.drivers || []).map(x => '<div class="row2"><span>' + esc(x.name) + '</span><span class="' + (x.covered ? "pos" : "warn") + '">' + (x.covered ? "covered by a verified feed" : x.has_source ? "feed not readable now" : "NOT VERIFIED: no feed connected") + '</span></div>').join("");
    h += '<h3>Source status</h3><table class="ptab"><thead><tr><th>Source</th><th>Type</th><th>Status</th><th>Last read (PKT)</th><th>Items</th><th>Problem</th></tr></thead><tbody>' + (n.sources || []).map(s => '<tr><td>' + esc(s.name) + '</td><td><span class="tg ' + esc(s.trust) + '">' + esc(s.trust) + '</span></td><td>' + (s.ok === true ? '<span class="pos">OK</span>' : s.ok === false ? '<span class="neg">FAILED</span>' : '<span class="mut">waiting</span>') + '</td><td class="mut">' + (s.last_success ? pk(s.last_success) : "never") + '</td><td>' + (s.n == null ? "-" : s.n) + '</td><td class="mut">' + esc(s.error || "") + '</td></tr>').join("") + '</tbody></table>';
    return h;
  }
  function renderScan(){
    const ORD = {READY: 0, NEAR: 1, WATCH: 2, "NO TRADE": 3, "DATA ERROR": 4};
    const rows = D.rows.filter(r => r.category !== "other").map(r => ({r: r, st: D.stateOfSummary(r.summary)}));
    rows.sort((a, b) => (ORD[a.st] == null ? 9 : ORD[a.st]) - (ORD[b.st] == null ? 9 : ORD[b.st]));
    return '<div class="mut sm" style="margin-bottom:4px">All watchlist markets, checked in the background. NO TRADE is a normal and important result. Same rules as the Analyze button.</div><table class="ptab"><thead><tr><th>Market</th><th>State</th><th>Side</th><th>Score</th><th>Where price is now</th><th>Checked</th><th>Note</th></tr></thead><tbody>' + rows.map(x => {
      const s = x.r.summary, p = s && s.plan, z = p && p.zone, t = D.ticks[x.r.symbol];
      let where = "";
      if(z && t && (x.st === "READY" || x.st === "NEAR" || x.st === "WATCH")){ const bid = t.bid; where = bid >= z.bottom && bid <= z.top ? "inside the entry zone" : (bid < z.bottom ? "needs to rise " + D.num(z.bottom - bid, s.digits) : "needs to fall " + D.num(bid - z.top, s.digits)) + " to the zone"; }
      const ch = s && s.analyzed_at ? Math.max(0, Math.round((Date.now() - new Date(s.analyzed_at)) / 60000)) : null;
      return '<tr data-sym="' + esc(x.r.symbol) + '" style="cursor:pointer"><td><b>' + esc(x.r.symbol) + '</b></td><td>' + (x.st ? pill(x.st) : '<span class="mut">waiting</span>') + '</td><td class="' + (s && s.direction === "BUY" ? "pos" : s && s.direction === "SELL" ? "neg" : "mut") + '">' + esc(s && s.direction ? s.direction : "-") + '</td><td>' + (s && s.score != null ? s.score : "-") + '</td><td class="mut">' + esc(where) + '</td><td class="mut">' + (ch == null ? "-" : ch < 1 ? "just now" : ch + " min ago") + '</td><td class="mut">' + esc(s ? (x.st === "NO TRADE" || x.st === "DATA ERROR" ? s.idle_reason : (s.need || []).join("; ")) : (x.r.error || "")) + '</td></tr>';
    }).join("") + '</tbody></table>';
  }
  const classic = name => '<div class="mut" style="padding:8px;line-height:1.6">The ' + esc(name) + ' tab is still in the classic view and moves here in the next step.<br><a href="/classic">Open the classic view</a></div>';
  function renderTab(){
    let h = "";
    if(D.tab === "technical") h = renderTech();
    else if(D.tab === "fund") h = renderFundFull();
    else if(D.tab === "scanner") h = renderScan();
    else if(D.tabs2 && D.tabs2[D.tab]){
      const body = $("tabbody"), c = D.tabs2[D.tab];
      if(body._custom !== D.tab){ body.innerHTML = '<div id="ptab"></div>'; body._custom = D.tab; body._h = null; c.mount($("ptab")); }
      if(c.update) c.update();
      return;
    }
    else h = classic(D.tab === "journal" ? "Trade Journal" : D.tab === "alerts" ? "Alerts" : "Market Trend");
    { const tb = $("tabbody"); tb._custom = null; D.setHtml(tb, h); }
  }
  $("tabbody").addEventListener("click", async e => {
    const tr = e.target.closest("tr[data-sym]");
    if(tr){ D.select(tr.dataset.sym); return; }
    if(e.target.closest("#fd_upd")){
      e.target.closest("#fd_upd").disabled = true;
      try{ await D.post("/api/news/refresh", {}); }catch(err){}
    }
  });

  // ---------- READY bar and sound ----------
  let seenReady = null;
  function beep(){
    try{ const ac = new (window.AudioContext || window.webkitAudioContext)(), o = ac.createOscillator(), g = ac.createGain(); o.frequency.value = 990; g.gain.value = 0.05; o.connect(g); g.connect(ac.destination); o.start(); setTimeout(() => { o.stop(); ac.close(); }, 400); }catch(e){}
  }
  function renderReady(){
    const list = D.rows.filter(r => D.stateOfSummary(r.summary) === "READY"), bar = $("readybar");
    if(!list.length){ bar.hidden = true; bar.innerHTML = ""; }
    else { bar.hidden = false; D.setHtml(bar, '<b class="pos">READY</b> ' + list.map(r => '<a data-sym="' + esc(r.symbol) + '">' + esc(r.symbol) + ' ' + esc(r.summary.direction) + '</a>').join(" &middot; ") + ' <span class="mut">The checklist passed. Check the news, then place any trade yourself. It is not a prediction.</span>'); }
    const keys = list.map(r => r.symbol + ":" + r.summary.direction);
    if(seenReady === null){ seenReady = keys; return; }
    const fresh = keys.filter(k => seenReady.indexOf(k) < 0);
    seenReady = keys;
    if(fresh.length) beep();
  }
  $("readybar").onclick = e => { const a = e.target.closest("a[data-sym]"); if(a) D.select(a.dataset.sym); };

  // ---------- wiring ----------
  let lastWl = "";
  D.on("boot", () => { buildCats(); buildTfs(); buildSymSel(); buildTabs(); $("auto").checked = D.auto(); renderClocks(); renderTimeline(); lastWl = D.wl.join(","); renderWatch(); });
  D.on("symbol", () => { buildSymSel(); $("selmsg").textContent = ""; renderStrip(); renderDecision(); renderPlan(); renderFund(); renderCal(); renderTab(); renderWatch(); });
  D.on("ticks", () => { renderWatch(); renderStrip(); renderChips(); if(D.tab === "scanner") renderTab(); });
  D.on("rows", () => { const k = D.wl.join(","); if(k !== lastWl){ lastWl = k; buildSymSel(); } renderWatch(); renderReady(); if(D.tab === "scanner") renderTab(); });
  D.on("analysis-start", () => renderDecision());
  D.on("analysis-end", () => renderDecision());
  D.on("analysis", () => { renderDecision(); renderPlan(); renderStrip(); renderTab(); });
  D.on("analysis-error", x => { $("selmsg").textContent = "Analysis failed for " + x.sym + ": " + x.error; });
  D.on("news", () => { renderFund(); renderCal(); if(D.tab === "fund") renderTab(); });
  D.on("status", renderChips);
  D.on("tabs2-ready", renderTab);
  D.on("sess", () => { renderTimeline(); });
  setInterval(() => { renderClocks(); renderTimeline(); renderChips(); }, 1000);
  setInterval(() => { renderFund(); renderCal(); if(D.tab === "fund" || D.tab === "technical") renderTab(); }, 30000);

  const lowTall = () => D.store.get("lowtall", false);
  function applyLow(){ $("lower").style.height = lowTall() ? "52vh" : ""; }
  $("btn_low").onclick = () => { D.store.set("lowtall", !lowTall()); applyLow(); };
  applyLow();
  const vi = document.createElement("div");
  vi.id = "viewinfo";
  if(location.search.indexOf("debug") >= 0) document.body.appendChild(vi);
  const upVi = () => { vi.textContent = "view " + innerWidth + "x" + innerHeight; };
  upVi();
  window.addEventListener("resize", upVi);
  D.boot();
})();
// END OF FILE
