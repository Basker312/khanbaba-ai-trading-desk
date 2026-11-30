(function(){
  const $ = id => document.getElementById(id);
  const JH = {"X-Khanbaba": "1", "Content-Type": "application/json"};
  const BASE_TITLE = document.title;
  let D = null, busy = false, memSeen = null;
  const DG = {};

  const css = document.createElement("style");
  css.textContent = "#trendpanel table{font-size:12px}#trendpanel h3{margin:14px 0 6px}.trk{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:6px;margin:6px 0}.trk div{border:1px solid var(--line);border-radius:6px;padding:6px 8px}.trk span{display:block;color:var(--mut);font-size:11px;text-transform:uppercase}.trk b{font-size:16px}#trtoast{position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:100;background:#0b2d28;border:1px solid var(--green);border-radius:10px;padding:10px 14px;max-width:560px;box-shadow:0 8px 30px rgba(0,0,0,.6);font-size:13px;line-height:1.5}";
  document.head.appendChild(css);

  const f = (sym, v) => (v == null || isNaN(v)) ? "-" : Number(v).toFixed(DG[sym] != null ? DG[sym] : 5);
  const day = s => s ? String(s).slice(0, 10) : "-";
  const tm = s => s ? new Date(s).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hour12: false}) : "-";
  const fmtR = v => (v >= 0 ? "+" : "") + Number(v).toFixed(2) + "R";

  // ---------- panel and tab ----------
  const tabs = document.querySelector(".tabs"), host = document.querySelector(".tabbody");
  const panel = document.createElement("div");
  panel.className = "panel";
  panel.id = "trendpanel";
  panel.innerHTML = '<div id="trhead"></div><div id="trbody" class="mut" style="margin-top:8px">Loading...</div>';
  if(tabs && host){
    const btn = document.createElement("button");
    btn.textContent = "Trend";
    tabs.appendChild(btn);
    host.appendChild(panel);
    panel.style.display = "none";
    tabs.addEventListener("click", e => {
      const b = e.target.closest("button");
      if(!b) return;
      const mine = b === btn;
      panel.style.display = mine ? "block" : "none";
      if(mine){
        ["analysis", "scan"].forEach(id => { const el = $(id); const p = el && el.closest(".panel"); if(p) p.style.display = "none"; });
        const jp = $("journalpanel"); if(jp) jp.style.display = "none";
        tabs.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
      } else {
        btn.classList.remove("on");
      }
    });
  } else {
    document.body.appendChild(panel);
  }

  // ---------- small summary in the left panel ----------
  const sp = $("sigpanel");
  if(sp){
    const box = document.createElement("div");
    box.id = "trendbox";
    box.style.cssText = "font-size:12px;line-height:1.5;margin-bottom:6px;padding-bottom:6px;border-bottom:1px solid var(--line)";
    const h2 = sp.querySelector("h2");
    if(h2) h2.insertAdjacentElement("afterend", box); else sp.prepend(box);
  }

  // ---------- rendering ----------
  function tradesHtml(){
    const T = D.trades || [];
    if(!T.length) return '<div class="mut" style="font-size:12px;line-height:1.5">No signals yet. A signal needs a daily close beyond a 55-day high or low, so expect long quiet stretches (the backtest averaged roughly 25 to 35 a year across these markets).</div>';
    const by = {};
    (D.markets || []).forEach(m => { by[m.symbol] = m; });
    let h = '<table><thead><tr><th>Market</th><th>Side</th><th>Signal day</th><th>Entry</th><th>Stop</th><th>Exit / now</th><th>Net R</th><th>Status</th></tr></thead><tbody>';
    T.slice(0, 15).forEach(t => {
      const open = t.status === "open", m = by[t.symbol];
      const lvl = open && m ? (t.side === "BUY" ? m.exit_long : m.exit_short) : null;
      h += '<tr><td><b>' + esc(t.symbol) + '</b></td><td class="' + (t.side === "BUY" ? "pos" : "neg") + '">' + esc(t.side) + '</td><td class="mut">' + day(t.signal_time) + '</td><td>' + f(t.symbol, t.entry) + '</td><td>' + f(t.symbol, t.stop) + '</td><td>' +
        (open ? f(t.symbol, t.mark) : f(t.symbol, t.exit_price) + ' <span class="mut">' + esc(t.reason) + '</span>') + '</td><td class="' + (t.net_r >= 0 ? "pos" : "neg") + '">' + fmtR(t.net_r) + '</td><td>' +
        (open ? '<span class="warn">OPEN</span><div class="mut" style="font-size:11px">exits if a daily close is ' + (t.side === "BUY" ? "below " : "above ") + f(t.symbol, lvl) + '</div>' : '<span class="mut">closed</span>') + '</td></tr>';
    });
    return h + '</tbody></table>';
  }

  function watchHtml(){
    const M = (D.markets || []).filter(m => m.buy_trigger != null).slice();
    if(!M.length) return '<div class="mut">No market data yet.</div>';
    M.forEach(m => { m.near = Math.min(Math.abs(m.dist_buy), Math.abs(m.dist_sell)); });
    M.sort((a, b) => a.near - b.near);
    let h = '<table><thead><tr><th>Market</th><th>Price</th><th>Buy if a daily close is above</th><th>away</th><th>Sell if a daily close is below</th><th>away</th><th></th></tr></thead><tbody>';
    M.forEach(m => {
      const s = m.symbol;
      h += '<tr><td><b>' + esc(s) + '</b></td><td>' + f(s, m.price) + '</td><td>' + f(s, m.buy_trigger) + '</td><td class="mut">' + m.dist_buy.toFixed(1) + ' ATR</td><td>' + f(s, m.sell_trigger) + '</td><td class="mut">' + m.dist_sell.toFixed(1) + ' ATR</td><td>' +
        (m.position ? '<span class="warn">' + esc(m.position) + ' OPEN</span>' : (m.near < 1 ? '<span class="pos">NEAR</span>' : '<span class="mut">flat</span>')) + '</td></tr>';
    });
    return h + '</tbody></table><div class="mut" style="font-size:11px;margin-top:4px">"Away" is measured in ATR (average daily range); a negative number means price is already beyond the level, which only counts if the day closes there.</div>';
  }

  function resultsHtml(){
    const s = D.stats || {}, o = s.overall;
    let h = '';
    if(!o) h += '<div class="mut" style="font-size:12px">No closed trades yet.' + (s.open ? ' ' + s.open + ' open.' : '') + '</div>';
    else {
      const pf = o.profit_factor == null ? "no losses" : o.profit_factor.toFixed(2);
      h += '<div class="trk"><div><span>Closed</span><b>' + o.n + '</b></div><div><span>Win rate</span><b>' + o.win_rate.toFixed(0) + '%</b></div><div><span>Average</span><b class="' + (o.avg_r >= 0 ? "pos" : "neg") + '">' + fmtR(o.avg_r) + '</b></div><div><span>Profit factor</span><b>' + pf + '</b></div><div><span>Total</span><b>' + fmtR(o.total_r) + '</b></div><div><span>Max drawdown</span><b>' + o.max_drawdown_r.toFixed(1) + 'R</b></div></div>';
      if(o.n < 100) h += '<div class="warn" style="font-size:12px">Only ' + o.n + ' closed trades. Under about 100 these numbers are mostly luck.</div>';
    }
    h += '<div class="rec" style="margin-top:8px"><b>Backtest for comparison (since 2000, exploratory):</b> 627 trades, win 29.5%, average +0.19R, profit factor 1.30, 6 years below a previous peak, 23 losing trades in a row. Profit came from about ten big trades.<br><b>Rate:</b> roughly 25 to 35 signals a year across these markets, so reaching 100 closed trades takes about 3 to 4 years.</div>';
    return h;
  }

  function render(){
    if(!D) return;
    (D.markets || []).forEach(m => { DG[m.symbol] = m.digits; });
    const age = D.last_update ? (Date.now() - new Date(D.last_update)) / 60000 : null;
    const live = age != null && age < 40;
    $("trhead").innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap"><div><b>TREND FEED</b> <span class="chip">forward test &middot; paper only</span> <span class="lbtag ' + (live ? "pos" : "warn") + '">' + (D.updating ? "UPDATING" : live ? "ONLINE" : "WAITING") + '</span></div><div><span class="mut" style="font-size:12px">started ' + esc(D.start_date || "-") + ' &middot; updated ' + tm(D.last_update) + '</span> <button id="tr_upd">Update now</button></div></div>' +
      '<details class="rec" style="margin-top:6px"><summary style="cursor:pointer;color:var(--blue)">Rules (click to read)</summary>Rules (frozen, same as the backtest): buy on a daily close above the 55-day high, sell below the 55-day low; entry at the next daily open; stop 2 x ATR(20), never moved; exit on a daily close beyond the 20-day opposite extreme; no profit target. Nothing is traded: this only records what the rules do, so the results are honest. Swap costs are not included.</details>';
    $("trbody").className = "";
    $("trbody").innerHTML = (D.errors && D.errors.length ? '<div class="warn" style="font-size:12px;margin-bottom:6px">Problems: ' + esc(D.errors.join("; ")) + '</div>' : '') +
      '<h3>Signals and open trades</h3>' + tradesHtml() + '<h3>How close is each market to a breakout?</h3>' + watchHtml() + '<h3>Results so far</h3>' + resultsHtml();
    const tb = $("trendbox");
    if(tb){
      const near = (D.markets || []).filter(m => m.buy_trigger != null).map(m => ({m: m, n: Math.min(Math.abs(m.dist_buy), Math.abs(m.dist_sell)), side: Math.abs(m.dist_buy) <= Math.abs(m.dist_sell) ? "buy" : "sell"})).sort((a, b) => a.n - b.n)[0];
      tb.innerHTML = '<b>TREND FEED</b> <span class="lbtag ' + (live ? "pos" : "warn") + '">' + (live ? "ONLINE" : "WAITING") + '</span><div class="mut">open ' + ((D.stats || {}).open || 0) + ' &middot; closed ' + (((D.stats || {}).overall || {}).n || 0) + ' &middot; updated ' + tm(D.last_update) + '</div>' +
        (near ? '<div class="mut">nearest: ' + esc(near.m.symbol) + ' ' + near.side + ' trigger ' + near.n.toFixed(1) + ' ATR away</div>' : '');
    }
  }

  // ---------- new-signal alert ----------
  function beep(){
    try{
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      const o = ac.createOscillator(), g = ac.createGain();
      o.frequency.value = 880; g.gain.value = 0.05;
      o.connect(g); g.connect(ac.destination);
      o.start();
      setTimeout(() => { o.stop(); ac.close(); }, 250);
    }catch(e){}
  }
  function save(ids){
    memSeen = ids;
    try{ localStorage.setItem("kb_trend_seen", JSON.stringify(ids)); }catch(e){}
  }
  function showToast(fresh){
    let el = $("trtoast");
    if(!el){ el = document.createElement("div"); el.id = "trtoast"; document.body.appendChild(el); }
    el.innerHTML = '<b>NEW TREND SIGNAL (paper)</b><br>' + fresh.map(t => '<span class="' + (t.side === "BUY" ? "pos" : "neg") + '"><b>' + esc(t.side) + '</b></span> ' + esc(t.symbol) + ' &middot; entry at the daily open ' + f(t.symbol, t.entry) + ' &middot; stop ' + f(t.symbol, t.stop)).join("<br>") +
      '<br><button id="trtoast_x">Dismiss</button>';
    $("trtoast_x").onclick = () => { el.remove(); document.title = BASE_TITLE; };
    document.title = "(" + fresh.length + ") " + BASE_TITLE;
    beep();
  }
  function checkNew(){
    const T = D.trades || [], ids = T.map(t => t.id);
    let known = null;
    try{ known = JSON.parse(localStorage.getItem("kb_trend_seen") || "null"); }catch(e){ known = null; }
    if(known === null) known = memSeen;
    if(known === null){ save(ids); return; }   // first look: do not alert for what already exists
    const fresh = T.filter(t => known.indexOf(t.id) < 0);
    if(fresh.length){ showToast(fresh); save(ids); }
  }

  // ---------- data ----------
  async function load(){
    if(busy) return;
    busy = true;
    try{
      const res = await fetch("/api/trend");
      const j = await res.json();
      if(!res.ok) throw new Error(j.error || "error");
      D = j;
      render();
      checkNew();
    }catch(e){
      $("trbody").innerHTML = '<div class="neg">Trend feed error: ' + esc(e.message) + '</div>';
    }
    busy = false;
  }
  panel.addEventListener("click", async e => {
    if(!e.target.closest("#tr_upd")) return;
    e.target.closest("#tr_upd").disabled = true;
    await fetch("/api/trend/update", {method: "POST", headers: JH, body: "{}"});
    let k = 0;
    const t = setInterval(async () => { await load(); if(++k > 20 || (D && !D.updating)) clearInterval(t); }, 3000);
  });

  load();
  setInterval(load, 30000);
})();
