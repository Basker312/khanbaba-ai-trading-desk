(function(){
  "use strict";
  const D = window.DESK, $ = D.$, esc = D.esc;
  const TZ = "Asia/Karachi";
  const hm = iso => iso ? new Date(iso).toLocaleTimeString("en-GB", {timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false}) : "-";
  const pkt = iso => iso ? new Date(iso).toLocaleString("en-GB", {timeZone: TZ, weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false}) : "-";
  const dur = ms => { const m = Math.max(0, Math.floor(ms / 60000)), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60), mi = m % 60; return (d ? d + "d " : "") + ((h || d) ? h + "h " : "") + mi + "m"; };
  const LABEL = {structure: "H1 structure", htf: "Higher timeframes", liquidity: "Liquidity and targets", entry: "Entry zone", confirmation: "Confirmation", session: "Session", rr: "Risk-to-reward", news: "News"};
  const ALIAS = {gold: "XAUUSD", xau: "XAUUSD", silver: "XAGUSD", xag: "XAGUSD", copper: "XCUUSD", bitcoin: "BTCUSD", btc: "BTCUSD", ethereum: "ETHUSD", ether: "ETHUSD", eth: "ETHUSD",
    euro: "EURUSD", eur: "EURUSD", pound: "GBPUSD", sterling: "GBPUSD", cable: "GBPUSD", gbp: "GBPUSD", yen: "USDJPY", jpy: "USDJPY", aussie: "AUDUSD", aud: "AUDUSD", loonie: "USDCAD", cad: "USDCAD", kiwi: "NZDUSD", nzd: "NZDUSD"};
  const ORD = {READY: 0, NEAR: 1, WATCH: 2};

  const chip = $("chip_assist");
  if(chip){ chip.textContent = "Assistant: local"; chip.title = "A rule-based assistant that answers only from this app's own data. No AI service is connected."; }
  $("assist").innerHTML = '<h2>Assistant <span class="chip" title="Answers only from the data in this app. No AI model is connected.">rule-based</span><span class="grow"></span><button id="as_big" style="padding:1px 8px;font-size:11px" title="Make the assistant bigger or smaller">Expand</button></h2><div id="as_log"></div><div id="as_chips" class="seg"></div><div style="display:flex;gap:6px"><input id="as_in" placeholder="Ask: Analyze Gold, Why NO TRADE?, ..." style="flex:1;min-width:0"><button id="as_go" class="primary">Ask</button></div>';

  function addMsg(cls, html, detail){
    const log = $("as_log"), d = document.createElement("div");
    d.className = "msg " + cls;
    d.innerHTML = html + (detail ? ' <a class="more">More detail</a><div class="det mut" style="display:none;margin-top:4px">' + detail + '</div>' : "");
    log.appendChild(d);
    log.scrollTop = log.scrollHeight;
    return d;
  }
  $("as_log").onclick = e => { const a = e.target.closest("a.more"); if(a){ const det = a.parentNode.querySelector(".det"); const open = det.style.display !== "none"; det.style.display = open ? "none" : "block"; a.textContent = open ? "More detail" : "Less detail"; } };
  $("as_big").onclick = () => { const a = $("assist"); a.classList.toggle("big"); $("as_big").textContent = a.classList.contains("big") ? "Shrink" : "Expand"; $("as_log").scrollTop = $("as_log").scrollHeight; };
  const CHIPS = [["Analyze Gold", "Analyze Gold"], ["Strongest setup", "Find the strongest opportunity"], ["News today?", "Is there high-impact news today?"], ["Why NO TRADE?", "Why NO TRADE?"], ["BTC vs ETH", "Compare BTC and ETH"]];
  $("as_chips").innerHTML = CHIPS.map(c => '<button data-q="' + esc(c[1]) + '">' + esc(c[0]) + '</button>').join("");
  $("as_chips").onclick = e => { const b = e.target.closest("button"); if(b) ask(b.dataset.q || b.textContent); };
  $("as_go").onclick = () => { const v = $("as_in").value; $("as_in").value = ""; ask(v); };
  $("as_in").onkeydown = e => { if(e.key === "Enter"){ $("as_go").click(); } };

  function findSyms(t){
    const names = new Set(D.symbols.map(s => s.name)), out = [];
    (t.match(/[a-z0-9._#-]+/g) || []).forEach(w => {
      const s = ALIAS[w] || (names.has(w.toUpperCase()) ? w.toUpperCase() : null);
      if(s && out.indexOf(s) < 0) out.push(s);
    });
    return out;
  }
  function route(q){
    const t = q.toLowerCase(), syms = findSyms(t);
    if(/\b(help|what can you do|commands)\b/.test(t)) return {k: "help"};
    if(/\b(compare|versus|vs)\b/.test(t) && syms.length >= 2) return {k: "compare", syms: syms.slice(0, 2)};
    if(/\bwhy\b/.test(t) && /(no trade|not trad|nothing|wait|near|watch|no ticket|no setup)/.test(t)) return {k: "why", sym: syms[0] || D.sym};
    if(/(technical and fundamental|fundamental alignment|alignment)/.test(t)) return {k: "align"};
    if(/(london|new york|asian|asia).*(session|setup)|(setup|trade).*(london|new york|asian|asia)/.test(t)) return {k: "session", name: /london/.test(t) ? "London" : /new york/.test(t) ? "New York" : "Asian"};
    if(/(strongest|best|top|highest).*(opportunit|setup|trade|market)|find .*(opportunit|setup)|any (setup|trade)/.test(t)) return {k: "strongest"};
    if(/(high.?impact|big|major).*(news|event)|news today|is there.*news|any news|calendar today/.test(t)) return {k: "news"};
    if(/(fundamental|affecting|driving|drivers|moving|macro)/.test(t)) return {k: "fund", sym: syms[0] || D.sym};
    if(/\b(status|connected|connection|data fresh|is it live)\b/.test(t)) return {k: "status"};
    if(syms.length) return {k: "analyze", sym: syms[0]};
    if(/\b(analy[sz]e|this market|current market|this one)\b/.test(t)) return {k: "analyze", sym: D.sym};
    return {k: "unknown"};
  }

  async function getAnalysis(sym, force){
    const c = D.analysis[sym];
    if(!force && c && c.now && (Date.now() - new Date(c.now)) < 300000) return c;
    try{
      if(!force){
        const j = await D.api("/api/radar?focus=" + encodeURIComponent(sym) + "&since=0");
        const row = (j.rows || []).find(x => x.symbol === sym);
        if(j.focus && row && row.analyzed && j.now - row.analyzed < 300){ D.analysis[sym] = j.focus; return j.focus; }
      }
      const r = await D.api("/api/analyze/" + encodeURIComponent(sym));
      D.analysis[sym] = r;
      return r;
    }catch(e){ return null; }
  }
  function ranked(){
    return D.rows.filter(r => r.summary && ORD[r.summary.tier] != null).map(r => r.summary).sort((a, b) => ORD[a.tier] - ORD[b.tier] || (b.score || 0) - (a.score || 0));
  }
  const line = s => '<b class="' + (s.direction === "BUY" ? "pos" : "neg") + '">' + esc(s.direction) + '</b> ' + esc(s.symbol) + ' &mdash; ' + esc(s.tier) + (s.score != null ? ', score ' + s.score : '') + (s.need && s.need.length ? ' <span class="mut">(' + esc(s.need[0]) + ')</span>' : '');
  const foot = () => '<br><span class="mut">From this app\'s own data, ' + hm(new Date().toISOString()) + ' PKT. A checklist result, not a prediction.</span>';
  const structLine = a => ["W1", "D1", "H4", "H1", "M15", "M5"].filter(k => a.struct && a.struct[k]).map(k => k + " " + a.struct[k].bias).join(", ");

  async function aAnalyze(sym){
    if(sym !== D.sym) D.select(sym);
    const a = await getAnalysis(sym, false);
    if(!a) return {short: "I could not analyse " + esc(sym) + " right now (no data, or the server is busy). Try again in a moment."};
    const st = D.stateOf(a), p = a.plan, f = v => D.num(v, a.digits);
    let h = '<b>' + esc(sym) + ': ' + esc(st) + '</b>' + (a.score != null ? ' (score ' + a.score + '/100)' : '') + '<br>' + esc(D.why(a));
    if(p && (st === "READY" || st === "NEAR")){
      const real = p.targets.filter(t => String(t[0]).indexOf("estimate") < 0)[0], risk = Math.abs(p.entry - p.stop) || 1;
      h += '<br>' + esc(p.direction) + ' plan: entry ' + f(p.entry) + ', stop ' + f(p.stop) + (real ? ', first real target ' + f(real[1]) + ' (' + (Math.abs(real[1] - p.entry) / risk).toFixed(1) + 'R)' : '') + (st === "NEAR" ? ' (NOT READY: do not enter yet)' : '') + '.';
    }
    h += '<br>News: ' + esc(a.news_status ? a.news_status.text : "NOT VERIFIED");
    const det = '<div>' + esc(structLine(a)) + '</div>' + (a.components || []).map(c => '<div>' + esc(LABEL[c.key] || c.label) + ': ' + c.points + '/' + c.max + ' <span class="mut">' + esc(c.note) + '</span></div>').join("") + '<div>RSI(H1) ' + Number(a.rsi_h1).toFixed(0) + '. Market: ' + esc(a.market_text || "") + '.</div>';
    return {short: h + foot(), detail: det};
  }
  function aStrongest(){
    const L = ranked(), checked = D.rows.filter(r => r.summary).length;
    if(!L.length) return {short: "No market is READY, NEAR or WATCH right now (" + checked + " of " + D.rows.length + " checked). NO TRADE everywhere is a normal result." + foot()};
    const top = L.slice(0, 3);
    return {short: '<b>Strongest right now:</b><br>' + top.map((s, i) => (i + 1) + '. ' + line(s)).join("<br>") + (top[0].tier === "READY" ? '<br>The checklist passed for the first one: check the news, then place any trade yourself.' : '<br>None is READY yet: do not enter on a NEAR or WATCH.') + foot(),
      detail: L.length > 3 ? L.slice(3, 8).map(s => '<div>' + line(s) + '</div>').join("") : null};
  }
  async function aCompare(pair){
    const [A, B] = await Promise.all(pair.map(s => getAnalysis(s, false)));
    if(!A || !B) return {short: "I could not get both analyses right now. Try again in a moment."};
    const one = (s, a) => { const st = D.stateOf(a), t = D.ticks[s]; return '<b>' + esc(s) + '</b>: ' + esc(st) + (a.score != null ? ', score ' + a.score : '') + '; D1 ' + esc((a.struct.D1 || {}).bias) + ', H4 ' + esc((a.struct.H4 || {}).bias) + (t && t.change_pct != null ? '; today ' + (t.change_pct >= 0 ? "+" : "") + t.change_pct.toFixed(2) + '%' : '') + '; news ' + esc(a.news_status ? a.news_status.level : "NOT VERIFIED"); };
    const rk = a => ({READY: 0, NEAR: 1, WATCH: 2, "NO TRADE": 3, "DATA ERROR": 4}[D.stateOf(a)] == null ? 9 : {READY: 0, NEAR: 1, WATCH: 2, "NO TRADE": 3, "DATA ERROR": 4}[D.stateOf(a)]);
    const better = rk(A) < rk(B) ? pair[0] : rk(B) < rk(A) ? pair[1] : ((A.score || 0) >= (B.score || 0) ? pair[0] : pair[1]);
    const tie = rk(A) === rk(B) && (A.score || 0) === (B.score || 0);
    return {short: one(pair[0], A) + '<br>' + one(pair[1], B) + '<br>' + (tie ? 'No difference in setup quality: both are ' + esc(D.stateOf(A)) + '.' : 'Better setup quality right now: <b>' + esc(better) + '</b>.') + (rk(A) >= 3 && rk(B) >= 3 ? ' Neither has a valid setup.' : '') + foot(),
      detail: '<div>' + esc(pair[0]) + ': ' + esc(D.why(A)) + '</div><div>' + esc(pair[1]) + ': ' + esc(D.why(B)) + '</div>'};
  }
  async function aWhy(sym){
    const a = await getAnalysis(sym, false);
    if(!a) return {short: "I do not have an analysis for " + esc(sym) + " yet. Press Analyze first."};
    const st = D.stateOf(a);
    if(st === "READY") return {short: esc(sym) + " is READY, not NO TRADE: the checklist passed. Check the news and place any trade yourself." + foot()};
    const weak = (a.components || []).filter(c => c.key !== "news" && c.max && c.points / c.max < 0.5).sort((x, y) => x.points / x.max - y.points / y.max);
    return {short: '<b>' + esc(sym) + ' is ' + esc(st) + '.</b><br>' + esc(D.why(a)) + foot(),
      detail: weak.length ? weak.map(c => '<div>' + esc(LABEL[c.key] || c.label) + ' ' + c.points + '/' + c.max + ': ' + esc(c.note) + '</div>').join("") : null};
  }
  async function aFund(sym){
    const n = await D.api("/api/news?symbol=" + encodeURIComponent(sym));
    const cov = (n.drivers || []).filter(d => d.covered).map(d => d.name), unc = (n.drivers || []).filter(d => !d.covered).map(d => d.name);
    const ev = (n.events || []).find(e => e.impact === "High" || e.impact === "Medium") || (n.events || [])[0];
    let h = '<b>' + esc(sym) + ' (' + esc((n.currencies || []).join("/")) + ')</b><br>Fundamental bias: <b class="warn">NOT VERIFIED</b> (the feeds do not say whether news is bullish or bearish).<br>News risk: ' + esc(n.risk.level) + '. ' + esc(n.risk.text);
    if(ev) h += '<br>Next event: ' + esc(ev.title) + ' (' + esc(ev.currency) + ', ' + esc(ev.impact) + ') ' + pkt(ev.time) + ' PKT, forecast ' + esc(ev.forecast || "-") + ', previous ' + esc(ev.previous || "-") + '.';
    h += '<br>Drivers with a verified feed: ' + (cov.length ? esc(cov.join("; ")) : "none") + '.<br>Not verified (no feed): ' + (unc.length ? esc(unc.join("; ")) : "none") + '.';
    const hs = (n.headlines || []).slice(0, 3);
    return {short: h + foot(), detail: hs.length ? '<div>Latest official statements:</div>' + hs.map(x => '<div>' + esc(x.title) + ' <span class="mut">(' + esc(x.source_name) + ', ' + (x.published ? pkt(x.published) : "-") + ' PKT)</span></div>').join("") : '<div>No official statements are available for these currencies.</div>'};
  }
  async function aNews(){
    const j = await D.api("/api/calendar?hours=24");
    if(!j.calendar_ok) return {short: "NOT VERIFIED: the calendar feed is not readable right now, so I cannot say whether high-impact news is coming. Check an economic calendar yourself." + foot()};
    const L = j.events || [], cov = j.covered_until ? new Date(j.covered_until) : null, short = cov && cov < new Date(Date.now() + 24 * 3600000);
    let h = L.length ? '<b>' + L.length + ' high-impact event' + (L.length > 1 ? "s" : "") + ' in the next 24 hours:</b><br>' + L.slice(0, 6).map(e => pkt(e.time) + ' PKT: ' + esc(e.currency) + ' ' + esc(e.title) + (e.forecast ? ' (forecast ' + esc(e.forecast) + ', previous ' + esc(e.previous || "-") + ')' : '')).join("<br>") : 'No high-impact events in the next 24 hours in the calendar feed.';
    if(short) h += '<br><span class="warn">The calendar only covers until ' + pkt(j.covered_until) + ' PKT, so later events are not known.</span>';
    return {short: h + '<br><span class="mut">Calendar: unofficial public feed.</span>' + foot()};
  }
  function aSession(name){
    const ss = D.sess && D.sess.sessions, s = ss && ss[name], L = ranked().filter(x => x.tier === "READY" || x.tier === "NEAR");
    let h = s ? '<b>' + esc(name) + ' session is ' + (s.active ? "OPEN" : "CLOSED") + '</b> (' + (s.active ? "closes " : "opens ") + pkt(s.active ? s.end : s.start) + ' PKT, in ' + dur(new Date(s.active ? s.end : s.start) - Date.now()) + ').<br>' : esc(name) + ' session times are not loaded yet.<br>';
    h += L.length ? 'Setups to look at now:<br>' + L.slice(0, 4).map(line).join("<br>") : 'No market is READY or NEAR right now.';
    return {short: h + '<br><span class="mut">A valid setup here means READY (all checks passed). Session timing only affects the score; it does not create setups.</span>' + foot()};
  }
  async function aAlign(){
    const L = ranked().slice(0, 3);
    if(!L.length) return {short: "No market is READY, NEAR or WATCH, so there is nothing to align." + foot()};
    const news = await Promise.all(L.map(s => D.api("/api/news?symbol=" + encodeURIComponent(s.symbol)).catch(() => null)));
    return {short: '<b>Technical ranking:</b><br>' + L.map((s, i) => (i + 1) + '. ' + line(s) + (news[i] ? ' &middot; news ' + esc(news[i].risk.level) : '')).join("<br>") + '<br><b class="warn">Fundamental alignment cannot be assessed:</b> the feeds show events and official statements but no verified source says whether they favour buying or selling. Only the news risk is checked.' + foot()};
  }
  async function aStatus(){
    const m = D.status && D.status.mt5, t = D.ticks[D.sym], checked = D.rows.filter(r => r.summary).length;
    let n = null;
    try{ n = await D.api("/api/news?symbol=" + encodeURIComponent(D.sym || "EURUSD")); }catch(e){}
    return {short: 'MT5: ' + (m && m.connected ? "connected" + (m.demo ? " (demo account)" : "") : "not connected") + '.<br>Price for ' + esc(D.sym || "-") + ': ' + (t ? (t.age_s > 10800 ? "market closed, last price " + dur(t.age_s * 1000) + " ago" : "updated " + Math.round(t.age_s) + "s ago") : "none yet") + '.<br>Radar: ' + checked + ' of ' + D.rows.length + ' markets checked.' + (n ? '<br>News feeds: ' + (n.sources || []).filter(s => s.ok === true).length + ' of ' + (n.sources || []).length + ' readable.' : '') + foot()};
  }
  function help(){
    return {short: 'I answer only from this app\'s own data (analysis, scanner, news feeds). Try:<br>&bull; Analyze Gold<br>&bull; Find the strongest opportunity<br>&bull; Compare BTC and ETH<br>&bull; What is affecting Gold fundamentally?<br>&bull; Is there high-impact news today?<br>&bull; Find a valid London session setup<br>&bull; Why NO TRADE?<br>&bull; Which market has the strongest technical and fundamental alignment?<br>&bull; Status<br><span class="mut">I do not predict prices and I never place trades.</span>'};
  }

  async function answer(q){
    const r = route(q);
    try{
      if(r.k === "help") return help();
      if(r.k === "analyze") return await aAnalyze(r.sym);
      if(r.k === "strongest") return aStrongest();
      if(r.k === "compare") return await aCompare(r.syms);
      if(r.k === "why") return await aWhy(r.sym);
      if(r.k === "fund") return await aFund(r.sym);
      if(r.k === "news") return await aNews();
      if(r.k === "session") return aSession(r.name);
      if(r.k === "align") return await aAlign();
      if(r.k === "status") return await aStatus();
    }catch(e){ return {short: "Sorry, that failed: " + esc(e.message || String(e))}; }
    return {short: "I did not understand that. " + help().short};
  }
  let busy = false;
  async function ask(q){
    q = String(q || "").trim();
    if(!q || busy) return;
    busy = true; $("as_go").disabled = true;
    addMsg("u", esc(q));
    const th = addMsg("a", '<span class="mut">Thinking...</span>');
    const a = await answer(q);
    th.remove();
    addMsg("a", a.short, a.detail);
    busy = false; $("as_go").disabled = false;
  }
  addMsg("a", "Hello. I answer only from this app's own data and say so when I do not know. Pick a question below or type your own.");
})();
// END OF FILE
