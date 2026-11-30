(function(){
  const $ = id => document.getElementById(id);
  const JH = {"X-Khanbaba": "1", "Content-Type": "application/json"};
  const KB = window.KB = {lastA: null};
  let ALL = [], DESC = {}, WL = [];
  let cur = null, curTick = null, prevBar = null;
  let busyT = false, busyL = false, busyFlag = false, terminalOk = true, lastResp = 0;
  const last = {};

  const css = document.createElement("style");
  css.textContent = "#livebar .lbrow{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:3px 0}#symsel{min-width:260px;max-width:100%;font-size:15px}#symfilter{width:200px}#lbprice b{font-variant-numeric:tabular-nums;font-size:20px}.lbtag{font-size:12px;border-radius:10px;padding:1px 9px;border:1px solid var(--line)}#wl td{transition:background .3s}.fl-up{background:rgba(46,160,67,.35)}.fl-dn{background:rgba(248,81,73,.35)}";
  document.head.appendChild(css);

  // hide the old typed-symbol form: the pull-down replaces it
  const oldForm = $("newsym") && $("newsym").parentElement;
  if(oldForm) oldForm.style.display = "none";
  if($("addmsg")) $("addmsg").style.display = "none";

  function optHtml(n){
    const d = DESC[n];
    const label = d ? n + "  \u00b7  " + d.slice(0, 38) : n;
    return '<option value="' + esc(n) + '">' + esc(label) + '</option>';
  }

  function buildSelect(){
    const f = ($("symfilter").value || "").trim().toUpperCase();
    const match = n => !f || n.indexOf(f) >= 0 || (DESC[n] || "").toUpperCase().indexOf(f) >= 0;
    let html = "";
    const wl = WL.filter(match);
    if(wl.length) html += '<optgroup label="My watchlist">' + wl.map(optHtml).join("") + '</optgroup>';
    const groups = {};
    ALL.forEach(s => { if(match(s.name)){ (groups[s.group] = groups[s.group] || []).push(s.name); } });
    Object.keys(groups).sort().forEach(g => {
      html += '<optgroup label="' + esc(g) + '">' + groups[g].map(optHtml).join("") + '</optgroup>';
    });
    const sel = $("symsel");
    sel.innerHTML = html || '<option value="">no match</option>';
    if(cur && Array.prototype.some.call(sel.options, o => o.value === cur)) sel.value = cur;
  }

  function buildDatalist(){
    let dl = $("symlist");
    if(!dl){ dl = document.createElement("datalist"); dl.id = "symlist"; document.body.appendChild(dl); }
    dl.innerHTML = ALL.map(s => '<option value="' + esc(s.name) + '"></option>').join("");
    ["j_symbol", "newsym"].forEach(id => { const el = $(id); if(el) el.setAttribute("list", "symlist"); });
  }

  async function loadSymbols(){
    try{
      const res = await fetch("/api/symbols");
      const j = await res.json();
      if(!res.ok) throw new Error(j.error || "error");
      ALL = j.symbols; WL = j.watchlist;
      DESC = {}; ALL.forEach(s => { DESC[s.name] = s.desc; });
      buildSelect(); buildDatalist();
      return true;
    }catch(e){
      $("lb_msg").textContent = "Could not load the symbol list: " + e.message;
      return false;
    }
  }

  function selectSymbol(sym){
    sym = String(sym || "").trim().toUpperCase();
    if(!sym || sym === cur) return;
    cur = sym; curTick = null; KB.tick = null; prevBar = null;
    KB.lastA = null;
    const sel = $("symsel");
    if(!Array.prototype.some.call(sel.options, o => o.value === sym)){ $("symfilter").value = ""; buildSelect(); }
    sel.value = sym;
    $("lb_sym").textContent = sym;
    ["lb_bid", "lb_ask", "lb_spr", "lb_chg"].forEach(id => { $(id).textContent = "-"; });
    $("analysis").innerHTML = '<div class="mut">' + esc(sym) + ' selected. Press <b>Analyze</b> to run the full analysis and get its trade ticket.</div>';
    $("ticketbody").innerHTML = '<div class="mut">Analyze ' + esc(sym) + ' to see its ticket.</div>';
    if(window.KBChart) window.KBChart.setSymbol(sym);
    const js = $("j_symbol"); if(js) js.value = sym;
    const ns = $("newsym"); if(ns) ns.value = sym;
    document.querySelectorAll("#wl tr[data-sym]").forEach(t => t.classList.toggle("sel", t.dataset.sym === sym));
    pollTicks(); pollChart();
  }

  $("symsel").addEventListener("change", e => selectSymbol(e.target.value));
  $("symfilter").addEventListener("input", buildSelect);
  $("symfilter").addEventListener("keydown", e => {
    if(e.key === "Enter"){
      const o = $("symsel").options[0];
      if(o && o.value){ $("symsel").value = o.value; selectSymbol(o.value); }
    }
  });

  $("lb_analyze").addEventListener("click", () => {
    if(!cur){ $("lb_msg").textContent = "Choose a symbol first."; return; }
    $("lb_msg").textContent = "";
    const b = $("lb_analyze");
    b.disabled = true;
    Promise.resolve(analyze(cur)).finally(() => { b.disabled = false; });
  });

  $("lb_add").addEventListener("click", async () => {
    if(!cur) return;
    const res = await fetch("/api/watchlist/add", {method: "POST", headers: JH, body: JSON.stringify({name: cur, category: "auto"})});
    const j = await res.json();
    $("lb_msg").textContent = res.ok ? cur + " added to your watchlist" : (j.error || "failed");
    if(res.ok){
      if(WL.indexOf(cur) < 0) WL.push(cur);
      buildSelect();
      if(typeof loadWatchlist === "function") loadWatchlist();
    }
  });

  // keep the selector in sync when analysis is started from the watchlist or scanner
  const prevAnalyze = analyze;
  analyze = function(sym){
    selectSymbol(sym);
    return prevAnalyze(sym);
  };
  // ignore any analysis that finishes after the user has switched to another symbol
  const prevRender = renderAnalysis;
  renderAnalysis = function(r){
    if(cur && r.symbol !== cur) return;
    prevRender(r);
    KB.lastA = r;
  };

  function fmtAge(s){
    if(s < 60) return Math.round(s) + "s";
    if(s < 3600) return Math.round(s / 60) + "m";
    if(s < 86400) return Math.round(s / 3600) + "h";
    return Math.round(s / 86400) + "d";
  }
  function flash(el, cls){ el.classList.add(cls); setTimeout(() => el.classList.remove(cls), 350); }

  function updateBar(){
    const x = curTick;
    if(!x) return;
    const d = x.digits;
    $("lb_bid").textContent = x.bid.toFixed(d);
    $("lb_ask").textContent = x.ask.toFixed(d);
    $("lb_spr").textContent = (x.ask - x.bid).toFixed(d);
    if(prevBar != null && x.bid !== prevBar){ flash($("lb_bid"), x.bid > prevBar ? "fl-up" : "fl-dn"); }
    prevBar = x.bid;
    const c = $("lb_chg");
    if(x.change_pct != null){
      c.textContent = (x.change_pct >= 0 ? "+" : "") + x.change_pct.toFixed(2) + "% today";
      c.className = x.change_pct >= 0 ? "pos" : "neg";
    }
  }

  function updateTicketLive(){
    const a = KB.lastA, age = $("tkage");
    const old = $("tklive");
    if(!age || !a || !a.plan || a.symbol !== cur || !curTick){ if(old) old.remove(); return; }
    let el = old;
    if(!el){
      el = document.createElement("div");
      el.id = "tklive";
      el.style.cssText = "font-size:13px;margin:4px 0 6px";
      age.insertAdjacentElement("afterend", el);
    }
    const d = a.digits, p = a.plan, diff = curTick.bid - p.entry;
    el.innerHTML = 'Live now: bid <b>' + curTick.bid.toFixed(d) + '</b> / ask <b>' + curTick.ask.toFixed(d) +
      '</b> &middot; reference entry ' + p.entry.toFixed(d) + ' &middot; price is <span class="' + (diff >= 0 ? "pos" : "neg") + '">' +
      (diff >= 0 ? "+" : "") + diff.toFixed(d) + '</span> from it. The ticket numbers were calculated at analysis time.';
  }

  function applyTicks(t){
    document.querySelectorAll("#wl tr[data-sym]").forEach(tr => {
      const k = tr.dataset.sym, x = t[k];
      if(!x) return;
      const c = tr.children;
      if(c.length < 4) return;
      c[1].textContent = x.bid.toFixed(x.digits);
      const p = last[k];
      if(p != null && x.bid !== p) flash(c[1], x.bid > p ? "fl-up" : "fl-dn");
      last[k] = x.bid;
      if(x.change_pct != null){
        c[2].textContent = (x.change_pct >= 0 ? "+" : "") + x.change_pct.toFixed(2) + "%";
        c[2].className = x.change_pct >= 0 ? "pos" : "neg";
      }
      c[3].textContent = x.age_s > 600 ? "closed" : x.age_s < 60 ? "live" : fmtAge(x.age_s);
      c[3].className = x.age_s > 600 ? "mut" : x.age_s > 120 ? "warn" : "pos";
    });
    if(cur && t[cur]){ curTick = t[cur]; KB.tick = curTick; updateBar(); }
    updateTicketLive();
  }

  async function pollTicks(){
    if(busyT) return;
    busyT = true;
    try{
      const names = Array.prototype.map.call(document.querySelectorAll("#wl tr[data-sym]"), r => r.dataset.sym);
      if(cur && names.indexOf(cur) < 0) names.push(cur);
      if(!names.length) return;
      const res = await fetch("/api/ticks?symbols=" + encodeURIComponent(names.join(",")));
      const j = await res.json();
      lastResp = Date.now();
      if(j.busy){ busyFlag = true; return; }
      busyFlag = false;
      if(j.connected === false) terminalOk = false; else terminalOk = true;
      applyTicks(j.ticks || {});
    }catch(e){
      /* no response: the status tag will turn red after 5 seconds */
    }finally{ busyT = false; }
  }

  async function pollChart(){
    if(busyL || !cur || !window.KBChart) return;
    busyL = true;
    try{
      const res = await fetch("/api/live/" + encodeURIComponent(cur) + "/" + window.KBChart.tf());
      const j = await res.json();
      lastResp = Date.now();
      if(j.busy){ busyFlag = true; return; }
      if(!res.ok) return;
      window.KBChart.applyLive(j);
    }catch(e){
      /* ignore: next second tries again */
    }finally{ busyL = false; }
  }

  function refreshStatus(){
    const el = $("lb_dot");
    let cls = "neg", txt = "DISCONNECTED: the dashboard server is not responding";
    if(Date.now() - lastResp < 5000){
      if(busyFlag){ cls = "warn"; txt = "UPDATING (analysis running)"; }
      else if(!terminalOk){ cls = "neg"; txt = "MT5 IS NOT CONNECTED TO THE BROKER"; }
      else if(curTick){
        if(curTick.age_s > 10800){ cls = "mut"; txt = "Market closed: last price " + fmtAge(curTick.age_s) + " ago"; }
        else if(curTick.age_s > 30){ cls = "warn"; txt = "NO NEW TICK for " + fmtAge(curTick.age_s) + " (market quiet)"; }
        else { cls = "pos"; txt = "LIVE"; }
      } else { cls = "mut"; txt = "waiting for the first tick..."; }
    }
    el.className = "lbtag " + cls;
    el.textContent = "\u25CF " + txt;
  }

  async function start(){
    const ok = await loadSymbols();
    if(ok && !cur){
      const first = WL.indexOf("XAUUSD") >= 0 ? "XAUUSD" : (WL[0] || "EURUSD");
      selectSymbol(first);
    }
    setInterval(() => { pollTicks(); pollChart(); refreshStatus(); }, 1000);
    setInterval(loadSymbols, 60000);
  }
  start();
})();
