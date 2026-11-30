(function(){
  "use strict";
  const D = window.DESK, $ = D.$, esc = D.esc;
  const TZ = "Asia/Karachi";
  const PKO = {timeZone: TZ, weekday: "short", day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false};
  const pk = iso => iso ? new Date(iso).toLocaleString("en-GB", PKO) : "-";
  const hmm = iso => iso ? new Date(iso).toLocaleTimeString("en-GB", {timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false}) : "-";
  const tidy = x => (x == null || x === "") ? "" : parseFloat(Number(x).toPrecision(10));
  const fmtR = v => (v >= 0 ? "+" : "") + Number(v).toFixed(2) + "R";
  const bc = b => String(b || "").indexOf("Bull") === 0 ? "pos" : String(b || "").indexOf("Bear") === 0 ? "neg" : "mut";
  const dir = b => String(b || "").indexOf("Bull") === 0 ? "bull" : String(b || "").indexOf("Bear") === 0 ? "bear" : "";
  const arrow = b => dir(b) === "bull" ? '<span class="pos">&#9650;</span>' : dir(b) === "bear" ? '<span class="neg">&#9660;</span>' : '<span class="mut">&#8594;</span>';
  const impCls = i => i === "High" ? "neg" : i === "Medium" ? "warn" : "mut";

  D.beep = function(freq){
    try{ const ac = new (window.AudioContext || window.webkitAudioContext)(), o = ac.createOscillator(), g = ac.createGain(); o.frequency.value = freq || 880; g.gain.value = 0.05; o.connect(g); g.connect(ac.destination); o.start(); setTimeout(() => { o.stop(); ac.close(); }, 350); }catch(e){}
  };
  D.toast = function(title, lines, cls){
    let el = document.getElementById("kbtoast");
    if(!el){
      el = document.createElement("div"); el.id = "kbtoast";
      el.style.cssText = "position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:150;background:#111D30;border:1px solid var(--accent);border-radius:10px;padding:10px 14px;max-width:560px;box-shadow:0 8px 30px rgba(0,0,0,.6);font-size:13px;line-height:1.5";
      document.body.appendChild(el);
    }
    el.style.borderColor = cls === "warn" ? "var(--warn)" : cls === "good" ? "var(--bull)" : "var(--accent)";
    el.innerHTML = "<b>" + esc(title) + "</b><br>" + lines.map(esc).join("<br>") + '<br><button id="kbtoast_x" style="margin-top:4px">Dismiss</button>';
    document.getElementById("kbtoast_x").onclick = () => el.remove();
    D.beep(cls === "good" ? 990 : 660);
  };

  function modal(title, fields, okText){
    return new Promise(resolve => {
      const w = document.createElement("div");
      w.style.cssText = "position:fixed;inset:0;z-index:200;background:rgba(3,7,14,.7);display:flex;align-items:center;justify-content:center;padding:20px";
      w.innerHTML = '<div class="card" style="min-width:320px;max-width:440px;gap:8px"><h2>' + esc(title) + '</h2>' +
        fields.map((f, i) => '<label class="sm mut">' + esc(f.label) + '<input data-i="' + i + '" value="' + esc(f.value || "") + '" placeholder="' + esc(f.ph || "") + '" style="width:100%;margin-top:2px"></label>').join("") +
        '<div style="display:flex;gap:8px;justify-content:flex-end;margin-top:6px"><button data-x="0">Cancel</button><button data-x="1" class="primary">' + esc(okText || "OK") + '</button></div></div>';
      document.body.appendChild(w);
      const first = w.querySelector("input");
      if(first) first.focus();
      const done = v => { w.remove(); resolve(v); };
      w.addEventListener("click", e => {
        const b = e.target.closest("button[data-x]");
        if(b) done(b.dataset.x === "1" ? fields.map((f, i) => w.querySelector('input[data-i="' + i + '"]').value) : null);
        else if(e.target === w) done(null);
      });
      w.addEventListener("keydown", e => { if(e.key === "Escape") done(null); if(e.key === "Enter") w.querySelector('button[data-x="1"]').click(); });
    });
  }

  // ======================= TRADE JOURNAL =======================
  const JR = {trades: [], stats: null, busy: false};
  const gcell = (t, g) => {
    const keys = Object.keys(g || {});
    if(!keys.length) return "";
    return '<div class="sm mut" style="margin-top:6px">' + t + '</div><table class="ptab"><thead><tr><th></th><th>Trades</th><th>Win %</th><th>Avg R</th><th>PF</th><th>Total R</th></tr></thead><tbody>' +
      keys.map(k => { const a = g[k]; return '<tr><td>' + esc(k) + '</td><td>' + a.n + '</td><td>' + a.win_rate.toFixed(0) + '%</td><td class="' + (a.avg_r >= 0 ? "pos" : "neg") + '">' + a.avg_r.toFixed(2) + '</td><td>' + (a.profit_factor == null ? (a.total_r > 0 ? "no losses" : "-") : a.profit_factor.toFixed(2)) + '</td><td>' + a.total_r.toFixed(1) + '</td></tr>'; }).join("") + '</tbody></table>';
  };
  function jrStats(){
    const s = JR.stats, o = s && s.overall;
    const card = (l, v) => '<div class="stat"><span>' + l + '</span><b>' + v + '</b></div>';
    if(!s) return '<div class="mut sm">Loading...</div>';
    if(!o) return '<div class="mut sm">No closed trades yet.' + (s.open ? " " + s.open + " open." : "") + '</div>';
    const pf = o.profit_factor == null ? (o.total_r > 0 ? "no losses" : "-") : o.profit_factor.toFixed(2);
    return '<div class="stats">' + card("Closed", o.n) + card("Open", s.open) + card("Win rate", o.win_rate.toFixed(0) + "%") +
      card("Average R", '<span class="' + (o.avg_r >= 0 ? "pos" : "neg") + '">' + o.avg_r.toFixed(2) + '</span>') + card("Profit factor", pf) + card("Total R", o.total_r.toFixed(1)) + card("Max drawdown", o.max_drawdown_r.toFixed(1) + "R") + '</div>' +
      (o.n < 100 ? '<div class="warn sm">Only ' + o.n + ' closed trades. Under about 100, these numbers are mostly luck.</div>' : '') +
      '<details><summary class="sm" style="cursor:pointer;color:var(--accent)">Results by symbol, session and source</summary>' + gcell("By symbol", s.by_symbol) + gcell("By session", s.by_session) + gcell("By source (kept separate on purpose)", s.by_source) + '</details>';
  }
  function jrTable(){
    if(!JR.trades.length) return '<div class="mut sm">No trades logged yet.</div>';
    return '<table class="ptab"><thead><tr><th>#</th><th>Date (PKT)</th><th>Symbol</th><th>Dir</th><th>Entry</th><th>Stop</th><th>Source</th><th>Result</th><th></th></tr></thead><tbody>' +
      JR.trades.map(t => {
        const res = t.status === "open" ? '<span class="warn">open</span>' : '<span class="' + (t.result_r >= 0 ? "pos" : "neg") + '">' + fmtR(t.result_r) + '</span>';
        return '<tr title="' + esc(t.setup || "") + '"><td>' + t.id + '</td><td class="mut">' + pk(t.created_at) + '</td><td><b>' + esc(t.symbol) + '</b></td><td class="' + (t.direction === "BUY" ? "pos" : "neg") + '">' + esc(t.direction) + '</td><td>' + tidy(t.entry) + '</td><td>' + tidy(t.stop) + '</td><td class="mut">' + esc(t.source) + '</td><td>' + res + '</td><td style="white-space:nowrap">' +
          (t.status === "open" ? '<button data-a="close" data-id="' + t.id + '">Close</button> ' : '') + '<button data-a="shot" data-id="' + t.id + '">Shot</button> ' +
          (t.screenshot ? '<a href="/api/journal/shot/' + t.id + '" target="_blank" rel="noopener">view</a> ' : '') + '<button data-a="del" data-id="' + t.id + '">Del</button></td></tr>';
      }).join("") + '</tbody></table>';
  }
  function jrRender(){ if($("jr_stats")){ D.setHtml($("jr_stats"), jrStats()); D.setHtml($("jr_table"), jrTable()); } }
  async function jrLoad(){
    if(JR.busy) return;
    JR.busy = true;
    try{ const j = await D.api("/api/journal"); JR.trades = j.trades || []; JR.stats = j.stats; jrRender(); }
    catch(e){ const m = $("jr_msg"); if(m) m.textContent = "Journal error: " + e.message; }
    JR.busy = false;
  }
  function jrFill(){
    const r = D.analysis[D.sym], m = $("jr_msg"), p = r && r.plan, st = D.stateOf(r);
    if(!r || !p || st === "NO TRADE" || st === "DATA ERROR"){ m.textContent = "There is no trade plan to copy: the decision is " + (st || "not analysed yet") + "."; return; }
    const d = r.digits, f = v => v == null ? "" : Number(v).toFixed(d);
    $("jr_symbol").value = r.symbol; $("jr_dir").value = p.direction; $("jr_entry").value = f(p.entry); $("jr_stop").value = f(p.stop);
    [1, 2, 3].forEach(i => { $("jr_tp" + i).value = p.targets[i - 1] ? f(p.targets[i - 1][1]) : ""; });
    $("jr_risk").value = p.risk_percent; $("jr_lots").value = p.size && p.size.ok ? p.size.lots : "";
    $("jr_setup").value = "desk: score " + r.score + " " + st;
    const ses = (r.active_sessions || []).filter(x => ["Asian", "London", "New York"].indexOf(x) >= 0);
    $("jr_session").value = r.overlap ? "Overlap" : (ses[0] || "Other");
    m.textContent = "";
  }
  async function jrAdd(){
    const m = $("jr_msg"), v = id => $(id).value;
    m.textContent = "";
    try{
      await D.post("/api/journal/add", {symbol: v("jr_symbol"), direction: v("jr_dir"), entry: v("jr_entry"), stop: v("jr_stop"), tp1: v("jr_tp1"), tp2: v("jr_tp2"), tp3: v("jr_tp3"),
        risk_pct: v("jr_risk"), lots: v("jr_lots"), source: v("jr_source"), session: v("jr_session"), setup: v("jr_setup"), notes: v("jr_notes")});
      ["jr_entry", "jr_stop", "jr_tp1", "jr_tp2", "jr_tp3", "jr_lots", "jr_setup", "jr_notes"].forEach(id => { $(id).value = ""; });
      jrLoad();
    }catch(e){ m.textContent = e.message; }
  }
  async function jrAction(e){
    const b = e.target.closest("button[data-a]");
    if(!b) return;
    const id = Number(b.dataset.id), t = JR.trades.find(x => x.id === id), m = $("jr_msg");
    if(!t) return;
    try{
      if(b.dataset.a === "del"){
        if(confirm("Delete trade #" + id + " permanently?")){ await D.post("/api/journal/delete", {id: id}); jrLoad(); }
      } else if(b.dataset.a === "close"){
        const v = await modal("Close trade #" + id + " (" + t.symbol + " " + t.direction + ", entry " + tidy(t.entry) + ", stop " + tidy(t.stop) + ")",
          [{label: "Exit price", ph: "e.g. 3571.20"}, {label: "Notes (optional)"}, {label: "Mistakes (optional)"}], "Close trade");
        if(!v) return;
        const r = await D.post("/api/journal/close", {id: id, exit_price: v[0], notes: v[1], mistakes: v[2]});
        m.className = "sm " + (r.result_r >= 0 ? "pos" : "neg"); m.textContent = "Trade #" + id + " closed: " + fmtR(r.result_r);
        jrLoad();
      } else if(b.dataset.a === "shot"){
        const inp = document.createElement("input");
        inp.type = "file"; inp.accept = "image/png,image/jpeg";
        inp.onchange = async () => {
          const f = inp.files[0];
          if(!f) return;
          const res = await fetch("/api/journal/shot/" + id, {method: "POST", headers: {"X-Khanbaba": "1", "Content-Type": "application/octet-stream"}, body: await f.arrayBuffer()});
          const j = await res.json().catch(() => ({}));
          m.className = "sm " + (res.ok ? "pos" : "neg"); m.textContent = res.ok ? "Screenshot saved." : (j.error || "upload failed");
          jrLoad();
        };
        inp.click();
      }
    }catch(err){ m.className = "sm neg"; m.textContent = err.message; }
  }
  function jrMount(el){
    el.innerHTML = '<div id="jr_stats"></div><details id="jr_form" class="tc" style="margin:8px 0"><summary class="sm" style="cursor:pointer;color:var(--accent);font-weight:600">Log a trade</summary>' +
      '<datalist id="jr_syms">' + D.wl.map(s => '<option value="' + esc(s) + '"></option>').join("") + '</datalist><div class="frm">' +
      '<input id="jr_symbol" list="jr_syms" placeholder="Symbol"><select id="jr_dir"><option>BUY</option><option>SELL</option></select>' +
      '<input id="jr_entry" placeholder="Entry"><input id="jr_stop" placeholder="Stop loss"><input id="jr_tp1" placeholder="TP1"><input id="jr_tp2" placeholder="TP2"><input id="jr_tp3" placeholder="TP3">' +
      '<input id="jr_risk" placeholder="Risk %" value="0.5"><input id="jr_lots" placeholder="Lots">' +
      '<select id="jr_source"><option value="demo_manual">demo (I placed it)</option><option value="paper">paper (no order)</option><option value="simulated">simulated</option></select>' +
      '<select id="jr_session"><option>Asian</option><option>London</option><option>New York</option><option>Overlap</option><option>Other</option></select>' +
      '<input id="jr_setup" placeholder="Setup / reason"><input id="jr_notes" placeholder="Notes"></div>' +
      '<div style="display:flex;gap:8px;margin-top:6px;align-items:center;flex-wrap:wrap"><button id="jr_fill">Fill from current analysis</button><button id="jr_add" class="primary">Add trade to journal</button><span id="jr_msg" class="sm neg"></span></div></details>' +
      '<div id="jr_table"></div><div class="mut sm" style="margin-top:6px">Logging is for your own records. Nothing here places an order. Keep demo, paper and simulated results separate, and log losses honestly: this is the evidence that shows whether you have an edge.</div>';
    $("jr_fill").onclick = jrFill; $("jr_add").onclick = jrAdd; $("jr_table").onclick = jrAction;
    $("jr_symbol").value = D.sym || "";
    jrRender(); jrLoad();
  }

  // ======================= ALERTS =======================
  let alKey = "";
  function alChips(){
    const a = D.analysis[D.sym], out = [];
    if(!a || a.symbol !== D.sym) return out;
    const p = a.plan, st = D.stateOf(a);
    if(p && st !== "NO TRADE" && st !== "DATA ERROR"){ out.push(["Entry", p.entry], ["Stop loss", p.stop]); p.targets.forEach((t, i) => out.push(["Target " + (i + 1), t[1]])); }
    if(a.prev && a.prev.day){ out.push(["Yesterday high", a.prev.day.high], ["Yesterday low", a.prev.day.low]); }
    if(a.prev && a.prev.week){ out.push(["Last week high", a.prev.week.high], ["Last week low", a.prev.week.low]); }
    const h4 = a.struct && a.struct.H4;
    if(h4){ out.push(["Recent high (4h)", h4.last_high], ["Recent low (4h)", h4.last_low]); }
    return out.filter(x => x[1] != null);
  }
  function alList(){
    const L = D.alerts || [];
    if(!L.length) return '<div class="mut sm">No alerts yet.</div>';
    return '<table class="ptab"><thead><tr><th>Symbol</th><th>Fires when</th><th>Note</th><th>Status</th><th></th></tr></thead><tbody>' + L.map(a => {
      const cond = "price " + (a.op === "above" ? "rises to " : "falls to ") + tidy(a.price);
      const st = a.status === "triggered" ? '<span class="pos">REACHED ' + hmm(a.triggered_at) + ' at ' + tidy(a.trigger_price) + '</span>' : a.status === "cancelled" ? '<span class="mut">cancelled</span>' : '<span class="warn">waiting</span>';
      return '<tr><td><b>' + esc(a.symbol) + '</b></td><td>' + esc(cond) + '</td><td class="mut">' + esc(a.note || "") + '</td><td>' + st + '</td><td>' + (a.status === "active" ? '<button data-c="' + a.id + '">Cancel</button>' : '') + '</td></tr>';
    }).join("") + '</tbody></table>';
  }
  function alPreview(){
    const el = $("al_prev"), v = parseFloat($("al_price").value), t = D.ticks[D.sym];
    if(!el) return;
    el.textContent = (!isNaN(v) && t && v !== t.bid) ? "Will fire when the price " + (v > t.bid ? "rises to " : "falls to ") + tidy(v) + " (now " + D.num(t.bid, t.digits) + ", " + (Math.abs(v - t.bid) / t.bid * 100).toFixed(2) + "% away)." : "";
  }
  function alUpdate(){
    if(!$("al_sym")) return;
    const s = D.sym, t = D.ticks[s];
    $("al_sym").textContent = s || "-";
    $("al_now").textContent = t ? D.num(t.bid, t.digits) : "-";
    const items = alChips(), key = s + "|" + items.map(i => i[0] + i[1]).join(",");
    if(key !== alKey){
      alKey = key;
      $("al_chips")._items = items;
      $("al_chips").innerHTML = items.length ? items.map((it, i) => '<button data-i="' + i + '">' + esc(it[0]) + " " + D.num(it[1], t ? t.digits : 5) + '</button>').join("") : '<span class="mut sm">Analyze this symbol to get one-click levels, or type a price.</span>';
    }
    D.setHtml($("al_list"), alList());
    alPreview();
  }
  function alMount(el){
    el.innerHTML = '<div class="sm mut">Pick a price level for <b id="al_sym">-</b> (price now <b id="al_now">-</b>). You get a banner and a beep when it is reached, on any tab. Checked every few seconds while the dashboard runs; a very quick spike between checks can be missed. An alert only notifies you: it never trades.</div>' +
      '<div style="display:flex;gap:6px;flex-wrap:wrap;margin:6px 0"><input id="al_price" placeholder="Price level" style="width:130px"><input id="al_note" placeholder="Note (optional)" style="width:220px"><button id="al_add" class="primary">Add alert</button></div>' +
      '<div id="al_prev" class="sm mut"></div><div id="al_msg" class="sm neg"></div><div class="sm mut" style="margin-top:6px">Quick fill (after Analyze):</div><div id="al_chips" class="seg" style="margin:4px 0"></div><h3>Your alerts</h3><div id="al_list"></div>';
    alKey = "";
    $("al_price").oninput = alPreview;
    $("al_chips").onclick = e => { const b = e.target.closest("button[data-i]"); const it = b && $("al_chips")._items && $("al_chips")._items[Number(b.dataset.i)]; if(it){ const t = D.ticks[D.sym]; $("al_price").value = Number(it[1]).toFixed(t ? t.digits : 5); if(!$("al_note").value) $("al_note").value = it[0]; alPreview(); } };
    $("al_add").onclick = async () => {
      $("al_msg").textContent = "";
      try{ await D.post("/api/alerts/add", {symbol: D.sym, price: $("al_price").value, note: $("al_note").value}); $("al_price").value = ""; $("al_note").value = ""; alPoll(); }
      catch(e){ $("al_msg").textContent = e.message; }
    };
    $("al_list").onclick = async e => { const b = e.target.closest("button[data-c]"); if(b){ try{ await D.post("/api/alerts/cancel", {id: Number(b.dataset.c)}); alPoll(); }catch(err){ $("al_msg").textContent = err.message; } } };
    alUpdate();
  }
  let alBusy = false;
  async function alPoll(){
    if(alBusy) return;
    alBusy = true;
    try{
      const j = await D.api("/api/alerts");
      D.alerts = j.alerts || [];
      const trig = D.alerts.filter(a => a.status === "triggered"), ids = trig.map(a => a.id), known = D.store.get("alerts_seen", null);
      if(known === null) D.store.set("alerts_seen", ids);
      else {
        const fresh = trig.filter(a => known.indexOf(a.id) < 0);
        if(fresh.length){ D.store.set("alerts_seen", ids); D.toast("PRICE ALERT", fresh.map(a => a.symbol + " " + (a.op === "above" ? "rose to " : "fell to ") + tidy(a.price) + (a.note ? " · " + a.note : "")), "warn"); }
      }
      alUpdate();
    }catch(e){}
    alBusy = false;
  }

  // ======================= MARKET TREND =======================
  function biasHtml(){
    const B = D.bias;
    if(!B) return '<div class="mut sm">Loading...</div>';
    const rows = (B.rows || []).map(r => {
      const ds = ["W1", "D1", "H4"].map(k => dir(r[k]));
      let al = "not analysed yet", ord = 3;
      if(r.W1 || r.D1 || r.H4){
        if(ds[0] && ds[0] === ds[1] && ds[1] === ds[2]){ al = "all three " + (ds[0] === "bull" ? "bullish" : "bearish"); ord = 0; }
        else if(ds[0] && ds[0] === ds[1]){ al = "weekly and daily " + (ds[0] === "bull" ? "bullish" : "bearish"); ord = 1; }
        else { al = "mixed"; ord = 2; }
      }
      return {r: r, al: al, ord: ord};
    }).sort((a, b) => a.ord - b.ord || a.r.symbol.localeCompare(b.r.symbol));
    return '<div class="mut sm" style="margin-bottom:4px">Direction from swing structure (higher highs and lows = bullish). It describes the past and is not a forecast.</div><table class="ptab"><thead><tr><th>Market</th><th>Weekly</th><th>Daily</th><th>4H</th><th>Alignment</th><th>Today</th></tr></thead><tbody>' + rows.map(x => {
      const r = x.r, t = D.ticks[r.symbol], ch = t ? t.change_pct : null, c = k => r[k] ? arrow(r[k]) + ' <span class="' + bc(r[k]) + '">' + esc(String(r[k]).replace(/ \(.*\)/, "")) + '</span>' : '<span class="mut">-</span>';
      return '<tr data-sym="' + esc(r.symbol) + '" style="cursor:pointer"><td><b>' + esc(r.symbol) + '</b></td><td>' + c("W1") + '</td><td>' + c("D1") + '</td><td>' + c("H4") + '</td><td class="' + (x.ord === 0 ? "pos" : "mut") + '">' + esc(x.al) + '</td><td>' + (ch == null ? "-" : '<span class="' + (ch >= 0 ? "pos" : "neg") + '">' + (ch >= 0 ? "+" : "") + ch.toFixed(2) + '%</span>') + '</td></tr>';
    }).join("") + '</tbody></table>';
  }
  function breakoutHtml(){
    const T = D.trend;
    if(!T) return '<div class="mut sm">Loading the breakout test...</div>';
    const by = {};
    (T.markets || []).forEach(m => { by[m.symbol] = m; });
    const f = (s, v) => (v == null || isNaN(v)) ? "-" : Number(v).toFixed(by[s] && by[s].digits != null ? by[s].digits : 5);
    let h = '<div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:center"><div><b>Breakout forward test</b> <span class="chip">paper only &middot; nothing is traded</span></div><div class="mut sm">started ' + esc(T.start_date || "-") + ' &middot; updated ' + hmm(T.last_update) + ' PKT <button data-a="trend_upd">Update now</button></div></div>' +
      '<details class="sm mut"><summary style="cursor:pointer;color:var(--accent)">Rules (frozen, same as the backtest)</summary>Buy on a daily close above the 55-day high, sell below the 55-day low; entry at the next daily open; stop 2 x ATR(20), never moved; exit on a daily close beyond the 20-day opposite extreme; no profit target. It only records what the rules do. Swap costs are not included.</details>';
    if((T.errors || []).length) h += '<div class="warn sm">Problems: ' + esc(T.errors.join("; ")) + '</div>';
    const tr = (T.trades || []).slice(0, 10);
    h += '<h3>Signals and open trades</h3>' + (tr.length ? '<table class="ptab"><thead><tr><th>Market</th><th>Side</th><th>Signal day</th><th>Entry</th><th>Stop</th><th>Exit / now</th><th>Net R</th><th>Status</th></tr></thead><tbody>' + tr.map(t => {
      const open = t.status === "open";
      return '<tr><td><b>' + esc(t.symbol) + '</b></td><td class="' + (t.side === "BUY" ? "pos" : "neg") + '">' + esc(t.side) + '</td><td class="mut">' + esc(String(t.signal_time).slice(0, 10)) + '</td><td>' + f(t.symbol, t.entry) + '</td><td>' + f(t.symbol, t.stop) + '</td><td>' + (open ? f(t.symbol, t.mark) : f(t.symbol, t.exit_price) + ' <span class="mut">' + esc(t.reason) + '</span>') + '</td><td class="' + (t.net_r >= 0 ? "pos" : "neg") + '">' + fmtR(t.net_r) + '</td><td>' + (open ? '<span class="warn">OPEN</span>' : '<span class="mut">closed</span>') + '</td></tr>';
    }).join("") + '</tbody></table>' : '<div class="mut sm">No signals yet. A signal needs a daily close beyond a 55-day high or low, so expect long quiet stretches (roughly 25 to 35 a year across these markets in the backtest).</div>');
    const M = (T.markets || []).filter(m => m.buy_trigger != null).map(m => Object.assign({near: Math.min(Math.abs(m.dist_buy), Math.abs(m.dist_sell))}, m)).sort((a, b) => a.near - b.near);
    h += '<h3>How close is each market to a breakout?</h3>' + (M.length ? '<table class="ptab"><thead><tr><th>Market</th><th>Price</th><th>Buy above (daily close)</th><th>away</th><th>Sell below (daily close)</th><th>away</th><th></th></tr></thead><tbody>' + M.map(m => '<tr data-sym="' + esc(m.symbol) + '" style="cursor:pointer"><td><b>' + esc(m.symbol) + '</b></td><td>' + f(m.symbol, m.price) + '</td><td>' + f(m.symbol, m.buy_trigger) + '</td><td class="mut">' + m.dist_buy.toFixed(1) + ' ATR</td><td>' + f(m.symbol, m.sell_trigger) + '</td><td class="mut">' + m.dist_sell.toFixed(1) + ' ATR</td><td>' + (m.position ? '<span class="warn">' + esc(m.position) + ' OPEN</span>' : m.near < 1 ? '<span class="pos">NEAR</span>' : '<span class="mut">flat</span>') + '</td></tr>').join("") + '</tbody></table><div class="mut sm">"Away" is in ATR (average daily range). A negative number means price is already beyond the level; it only counts if the day closes there.</div>' : '<div class="mut sm">No market data yet.</div>');
    const o = T.stats && T.stats.overall;
    h += '<h3>Results so far</h3>' + (o ? '<div class="stats"><div class="stat"><span>Closed</span><b>' + o.n + '</b></div><div class="stat"><span>Win rate</span><b>' + o.win_rate.toFixed(0) + '%</b></div><div class="stat"><span>Average</span><b class="' + (o.avg_r >= 0 ? "pos" : "neg") + '">' + fmtR(o.avg_r) + '</b></div><div class="stat"><span>Total</span><b>' + fmtR(o.total_r) + '</b></div></div>' + (o.n < 100 ? '<div class="warn sm">Only ' + o.n + ' closed trades. Under about 100 these numbers are mostly luck.</div>' : '') : '<div class="mut sm">No closed trades yet.' + (T.stats && T.stats.open ? " " + T.stats.open + " open." : "") + '</div>') +
      '<div class="mut sm" style="margin-top:6px"><b>Backtest for comparison (since 2000, exploratory):</b> 627 trades, win 29.5%, average +0.19R, profit factor 1.30, 6 years below a previous peak, 23 losing trades in a row. The profit came from about ten big trades. Reaching 100 closed trades here takes about 3 to 4 years.</div>';
    return h;
  }
  function mtUpdate(){ const el = $("mt_body"); if(el) D.setHtml(el, '<h3 style="margin-top:0">Daily and weekly directional bias</h3>' + biasHtml() + '<h2 style="margin-top:14px">Breakout forward test</h2>' + breakoutHtml()); }
  function mtMount(el){
    el.innerHTML = '<div id="mt_body"></div>';
    $("mt_body").onclick = async e => {
      const tr = e.target.closest("tr[data-sym]");
      if(tr){ D.select(tr.dataset.sym); return; }
      if(e.target.closest("[data-a=trend_upd]")){ e.target.closest("button").disabled = true; try{ await D.post("/api/trend/update", {}); }catch(err){} setTimeout(trendPoll, 6000); }
    };
    mtUpdate();
  }
  let trBusy = false, bsBusy = false;
  async function trendPoll(){
    if(trBusy) return;
    trBusy = true;
    try{
      const j = await D.api("/api/trend");
      D.trend = j;
      const ids = (j.trades || []).map(t => t.id), known = D.store.get("trend_seen", null);
      if(known === null) D.store.set("trend_seen", ids);
      else {
        const fresh = (j.trades || []).filter(t => known.indexOf(t.id) < 0);
        if(fresh.length){ D.store.set("trend_seen", ids); D.toast("NEW BREAKOUT SIGNAL (paper)", fresh.map(t => t.side + " " + t.symbol + " · entry at the daily open " + tidy(t.entry) + " · stop " + tidy(t.stop)), "good"); }
      }
      if(D.tab === "trend") mtUpdate();
    }catch(e){}
    trBusy = false;
  }
  async function biasPoll(){
    if(bsBusy) return;
    bsBusy = true;
    try{ D.bias = await D.api("/api/bias"); if(D.tab === "trend") mtUpdate(); }catch(e){}
    bsBusy = false;
  }

  D.tabs2 = {journal: {mount: jrMount, update: jrRender}, alerts: {mount: alMount, update: alUpdate}, trend: {mount: mtMount, update: mtUpdate}};
  D.emit("tabs2-ready");
  setInterval(() => { const c = D.tabs2[D.tab]; if(c && $("ptab")) c.update(); }, 1000);
  setInterval(() => { if(D.tab === "journal") jrLoad(); }, 5000);
  setInterval(alPoll, 3000);
  setInterval(trendPoll, 30000);
  setInterval(biasPoll, 10000);
  alPoll(); trendPoll(); biasPoll();
})();
// END OF FILE
