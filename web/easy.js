(function(){
  const $ = id => document.getElementById(id);
  const deck = $("deck");
  if(!deck){ console.warn("easy view: the new layout is not on the page, skipped"); return; }

  const css = document.createElement("style");
  css.textContent = `
:root{color-scheme:dark}
#easybar{flex:none;display:flex;gap:16px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line);background:linear-gradient(90deg,#0b1a30,#0a1424)}
#easylight{width:48px;height:48px;border-radius:50%;flex:none;box-shadow:0 0 16px var(--c);background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.4),rgba(255,255,255,0) 60%),var(--c)}
.eb-main{flex:1;min-width:0}
.eb-head{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}
.eb-sym{font-size:15px;color:var(--mut);font-weight:600}
.eb-verdict{font-size:26px;font-weight:800;letter-spacing:.03em}
.eb-score{font-size:13px;color:var(--mut)}
.eb-why{font-size:16px;line-height:1.45;margin-top:2px}
.eb-do{font-size:14px;color:#c7d3e8;margin-top:3px}
.eb-note{font-size:11px;color:var(--mut);margin-top:3px}
.eb-chips{display:flex;flex-direction:column;gap:5px;align-items:flex-end;flex:none;max-width:340px}
.eb-chips .chip{font-size:12px}
#analysis .banner,#analysis .sv{display:none}
#wl td,#wl th{padding:5px 4px}
@media (max-width:900px){#easybar{flex-wrap:wrap}.eb-chips{align-items:flex-start;max-width:none}}
#helpdlg{position:fixed;inset:0;z-index:200;background:rgba(3,7,14,.82);display:flex;align-items:center;justify-content:center;padding:20px}
#helpdlg .hbox{max-width:780px;max-height:88vh;overflow:auto;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px 24px;line-height:1.55}
#helpdlg h3{color:var(--blue);margin:16px 0 6px}
#helpdlg dt{font-weight:700;margin-top:8px}
#helpdlg dd{margin:2px 0 0 0;color:#c7d3e8}
#helpdlg ol{padding-left:20px}
`;
  document.head.appendChild(css);

  // ---------- answer bar ----------
  const bar = document.createElement("div");
  bar.id = "easybar";
  deck.parentNode.insertBefore(bar, deck);
  let lastKey = "";

  const MKT = window.KBMKT = {}, MKT_PEND = {};
  async function loadMarket(sym){
    if(!sym || sym === "-" || MKT_PEND[sym]) return;
    MKT_PEND[sym] = true;
    try{ const r = await fetch("/api/market/" + encodeURIComponent(sym)); if(r.ok) MKT[sym] = await r.json(); }catch(e){}
    setTimeout(() => { MKT_PEND[sym] = false; }, 20000);
  }
  function marketChip(sym){
    loadMarket(sym);
    if(/^(BTC|ETH|LTC|XRP|SOL|DOGE|ADA|BNB)/.test(sym || "")) return {t: "Market: open 24/7 (crypto)", c: "pos"};
    const fx = MKT[sym] || ((typeof SESS !== "undefined" && SESS) ? SESS.forex : null);
    if(!fx) return {t: "Market: checking...", c: "mut"};
    if(fx.open) return {t: "Market: OPEN", c: "pos"};
    return {t: "Market: CLOSED" + (fx.reopen ? ", reopens " + fmtPKT(fx.reopen) + " PKT" : ""), c: "neg"};
  }
  function sessionChip(){
    const ss = (typeof SESS !== "undefined" && SESS && SESS.sessions) ? SESS.sessions : null;
    if(!ss) return {t: "Session: checking...", c: "mut"};
    if(ss["Overlap"] && ss["Overlap"].active) return {t: "Session: London/NY overlap (usually busiest)", c: "pos"};
    const names = ["Asian", "London", "New York"].filter(n => ss[n] && ss[n].active);
    return names.length ? {t: "Session: " + names.join(" + "), c: "pos"} : {t: "Session: none open (usually quiet)", c: "mut"};
  }

  function updateBar(){
    const a = (window.KB || {}).lastA;
    const symEl = $("lb_sym"), sym = symEl ? symEl.textContent : "-";
    let v, why, score = "";
    if(!a || a.symbol !== sym){
      v = {c: "#7d8fae", t: "Press Analyze", d: "Choose a symbol above, then press Analyze. You get a plain answer in 10 to 30 seconds."};
      why = sym && sym !== "-" ? esc(sym) + " is selected but has not been analysed yet." : "Choose a symbol to begin.";
    } else {
      const dec = a.decision || "", st = a.state || "";
      if(st === "DATA ERROR") v = {c: "#f4b942", t: "DATA ERROR", d: "Essential data is missing or old, so no decision is made. Check that MT5 is open and connected, then press Analyze again."};
      else if(dec.indexOf("SETUP") >= 0) v = {c: "#2dd4a0", t: dec, d: "A setup qualifies. Check the news calendar yourself, read the Trade Ticket on the right, then place any trade yourself in MT5. This page never places orders."};
      else if(dec.indexOf("WAIT") >= 0) v = {c: "#fbbf24", t: "NEAR", d: "Watch only. Do not enter yet. If price reaches the entry zone and the short timeframes confirm, this can become a setup."};
      else if(st === "WATCH") v = {c: "#38bdf8", t: "WATCH", d: "The market is developing but a setup is not close. Nothing to do yet; the radar keeps checking."};
      else v = {c: "#fb7185", t: "NO TRADE", d: "Do nothing. Not trading is a valid decision. Pick another symbol, or press Analyze again later."};
      const sv = $("analysis") && $("analysis").querySelector(".sv");
      why = sv ? sv.innerHTML.replace(/^\s*<b>Why:<\/b>\s*/, "") : "See the Analysis tab for the details.";
      score = a.score == null ? "no score: direction unclear" : "score " + a.score + " of 100 (needs 70)";
    }
    const mk = marketChip(sym), ss = sessionChip(), dot = $("lb_dot");
    const feed = dot ? {t: dot.textContent.replace("\u25CF", "").trim(), c: (dot.className.split(" ").pop() || "mut")} : null;
    const chips = [mk, ss].concat(feed ? [{t: "Price feed: " + feed.t, c: feed.c}] : []);
    const key = JSON.stringify([sym, v.t, v.c, score, why, chips]);
    if(key === lastKey) return;
    lastKey = key;
    bar.innerHTML = '<div id="easylight" style="--c:' + v.c + '"></div>' +
      '<div class="eb-main"><div class="eb-head"><span class="eb-sym">' + esc(sym) + '</span><span class="eb-verdict" style="color:' + v.c + '">' + esc(v.t) + '</span><span class="eb-score">' + score + '</span></div>' +
      '<div class="eb-why">' + why + '</div><div class="eb-do"><b>What to do:</b> ' + v.d + '</div>' +
      '<div class="eb-note">A checklist result, not a prediction. Backtests of these rules showed no proven edge. Analysis only: you place any trade yourself.</div></div>' +
      '<div class="eb-chips">' + chips.map(c => '<span class="chip"><span class="' + c.c + '">' + esc(c.t) + '</span></span>').join("") + '</div>';
  }

  // ---------- small clean-ups ----------
  function tidyWatch(){
    const tbl = $("wl") && $("wl").closest("table");
    if(!tbl) return;
    const th = tbl.querySelectorAll("th");
    if(th[3] && th[3].textContent === "Tick") th[3].textContent = "Feed";
    document.querySelectorAll("#wl tr[data-sym]").forEach(tr => {
      const c = tr.children[3];
      if(!c) return;
      const t = c.textContent.trim();
      if(/^\d+[hd]$/.test(t)){ c.textContent = "closed"; c.className = "mut"; }
      else if(/^\d+s$/.test(t)){ c.textContent = "live"; c.className = "pos"; }
    });
  }

  // ---------- help and terms ----------
  const STEPS = [
    "Pick a symbol from the list at the top. Type in the filter box to search (for example XAU or EUR).",
    "Press <b>Analyze</b> and wait 10 to 30 seconds.",
    "Read the coloured answer bar. <b>Red = NO TRADE</b> (do nothing), <b>amber = NEAR</b>, <b>green = SETUP</b>.",
    "Only on a green setup: read the Trade Ticket on the right, check an economic calendar yourself (news is not checked here), then place the trade yourself in MetaTrader 5 on your DEMO account.",
    "Log it in the Journal and close it with the exit price when it ends. After about 100 closed trades the statistics start to mean something.",
    "Expect the answer to be NO TRADE most of the time. Backtests of these rules showed no proven edge, so treat every signal as an idea to check, not a promise."
  ];
  const TERMS = [
    ["Bid, ask and spread", "Bid is the price you can sell at. Ask is the price you can buy at. The gap between them is the spread, a small cost you pay each time you open a trade. Some demo symbols show a spread of 0, which real accounts usually do not."],
    ["Lot", "The size of a trade. How much one lot is worth differs per market, so the dashboard reads it from your broker and works out a lot size that risks only about 0.5% of your balance."],
    ["Stop loss (SL)", "A price where the trade closes automatically to limit the loss. Always use one."],
    ["Take profit (TP)", "A price where the trade closes automatically to bank the profit."],
    ["R (risk multiple)", "Your risk unit. If the distance from entry to stop is 1R, a trade that reaches a target twice as far is +2R and a trade stopped out is -1R."],
    ["Risk-to-reward", "How much you aim to win compared with what you risk. 2R means the target is twice as far as the stop."],
    ["Entry zone (fair value gap)", "A price area left behind by a fast move (a gap between candles). Traders watch it as a place price may return to. It is a common idea, not a guarantee."],
    ["ATR", "Average True Range: the typical size of price swings. Stops are measured in ATRs so they scale with how fast the market moves."],
    ["Yesterday / last week high and low", "Levels many traders watch. Price often reacts around them. (Shown on the chart as purple lines.)"],
    ["Recent high / low (4h)", "The latest turning points on the 4-hour chart."],
    ["Bullish, bearish, sideways", "Bullish: price keeps making higher highs and higher lows. Bearish: lower highs and lower lows. Sideways: no clear direction."],
    ["M5, M15, H1, H4, D1, W1", "How long one candle lasts: 5 minutes, 15 minutes, 1 hour, 4 hours, 1 day, 1 week. The dashboard uses the big ones (D1, H4) for direction and the small ones for confirmation."],
    ["Setup score", "Points from a checklist, out of 100. It is not the chance of winning. Below 70 is NO TRADE."],
    ["NO TRADE, WAIT, SETUP", "NO TRADE: the checks failed, stay out. WAIT: the direction is clear but price is not at the entry zone or has not confirmed yet. SETUP: the checks passed (still not a guarantee)."],
    ["Pending order (Buy Limit / Sell Limit)", "An order that waits for price to reach a level before it opens. Use it when the entry is away from the current price."],
    ["Session and overlap", "Forex is usually busiest when London and New York are both open (the overlap)."],
    ["Demo account", "A practice account with fake money. This dashboard only works with demo accounts."]
  ];
  function openHelp(){
    const old = $("helpdlg");
    if(old) old.remove();
    const el = document.createElement("div");
    el.id = "helpdlg";
    el.innerHTML = '<div class="hbox"><div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:18px">How to use this page</b><button data-x="1">Close</button></div>' +
      '<ol>' + STEPS.map(s => '<li>' + s + '</li>').join("") + '</ol><h3>Terms in plain words</h3><dl>' +
      TERMS.map(t => '<dt>' + t[0] + '</dt><dd>' + t[1] + '</dd>').join("") + '</dl></div>';
    document.body.appendChild(el);
    el.addEventListener("click", e => { if(e.target === el || e.target.closest("[data-x]")) el.remove(); });
  }
  document.addEventListener("keydown", e => { if(e.key === "Escape"){ const d = $("helpdlg"); if(d) d.remove(); } });
  const row = document.querySelector("#livebar .lbrow");
  if(row){
    const hb = document.createElement("button");
    hb.textContent = "? Help and terms";
    hb.onclick = openHelp;
    row.appendChild(hb);
  }
  let seen = false;
  try{ seen = localStorage.getItem("kb_help_seen") === "1"; }catch(e){}
  if(!seen){
    try{ localStorage.setItem("kb_help_seen", "1"); }catch(e){}
    openHelp();
  }

  function tick(){
    [updateBar, tidyWatch].forEach(fn => { try{ fn(); }catch(e){} });
  }
  tick();
  setInterval(tick, 1000);
})();
