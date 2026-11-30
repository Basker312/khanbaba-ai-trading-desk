(function(){
  const $ = id => document.getElementById(id);
  const css = document.createElement("style");
  css.textContent = ".sv{font-size:15px;margin:8px 0 10px;line-height:1.5}.sk{display:grid;grid-template-columns:22px 1fr auto;gap:8px;padding:6px 0;border-bottom:1px solid var(--line);align-items:start}.sk .fact{color:var(--mut);font-size:13px}.sk .pts{color:var(--mut);font-variant-numeric:tabular-nums;white-space:nowrap}.sh{margin:14px 0 4px;color:var(--blue);font-size:13px;font-weight:600}.rec{font-size:13px;color:var(--mut);line-height:1.65}.rec b{color:var(--txt)}.sub{font-size:12px;font-weight:400;color:var(--mut);margin-top:1px}";
  document.head.appendChild(css);

  const NAMES = {structure: "H1 structure", htf: "Higher timeframes", liquidity: "Liquidity and targets",
    entry: "Entry zone", confirmation: "Confirmation", session: "Session", rr: "Risk-to-reward", news: "News"};

  const STRATEGY = [
    "<b>1.</b> Daily (D1) and 4-hour (H4) structure must point the same way. That sets BUY or SELL.",
    "<b>2.</b> Entry: price inside an unfilled fair value gap (H1 or M15), within 2 x H1 ATR of price.",
    "<b>3.</b> Stop: beyond the last M15 swing plus 0.5 x M15 ATR, never closer than 1 x M15 ATR.",
    "<b>4.</b> Targets: previous day, week and month high or low, H1 and H4 swings, equal highs or lows. At least 1.5R to the farthest real one.",
    "<b>5.</b> SETUP needs a score of 70 or more and M15/M5 confirmation. News is a safety gate: a high-impact event for the market's currencies blocks entries, and it adds no points."
  ];
  const RECORD = [
    "<b>Tested on:</b> EURUSD, GBPUSD, USDJPY, GBPJPY, XAUUSD (Exness demo data), spread and slippage included.",
    "<b>Last 180 days:</b> 184 trades, average +0.09R, profit factor 1.11.",
    "<b>Previous 180 days:</b> 130 trades, average -0.25R, profit factor 0.71.",
    "<b>Setups graded 70+ and confirmed:</b> 35 trades, -0.24R (far target) / +0.19R (near target); previous period 36 trades, -0.10R / -0.06R.",
    "<b>Result:</b> no proven edge after costs. Treat every signal as a checklist result, not a prediction."
  ];

  function build(r){
    const d = r.digits;
    const f = v => (v == null || isNaN(v)) ? "-" : Number(v).toFixed(d);
    const st = r.struct, p = r.plan, dec = r.decision, comps = r.components || [], dir = r.direction;
    const setup = dec.indexOf("SETUP") >= 0, wait = dec.indexOf("WAIT") >= 0;
    const cls = setup ? (dec.indexOf("BUY") >= 0 ? "buy" : "sell") : wait ? "wait" : "no";
    const get = k => comps.find(c => c.key === k);
    const conf = get("confirmation");
    const bc = b => b.indexOf("Bull") === 0 ? "pos" : b.indexOf("Bear") === 0 ? "neg" : "mut";
    const riskDist = p ? Math.abs(p.entry - p.stop) : 0;
    const rOf = lvl => riskDist ? Math.abs(lvl - p.entry) / riskDist : 0;
    const realT = p ? p.targets.filter(t => String(t[0]).indexOf("estimate") < 0) : [];

    // ---- one-line reason ----
    let why;
    if(!dir){
      why = "No trade: Daily is " + esc(st.D1.bias) + " and 4H is " + esc(st.H4.bias) + ". Both must point the same way before any entry is considered.";
    } else if(dec === "NO TRADE"){
      if(r.blockers && r.blockers.length){
        why = "No trade: " + esc(r.blockers[0]) + ".";
      } else {
        const weak = comps.filter(c => c.key !== "news" && c.max).map(c => ({k: c.key, v: c.points / c.max}))
          .sort((a, b) => a.v - b.v).slice(0, 2).map(x => NAMES[x.k]);
        why = "No trade: score " + r.score + " is below the 70 minimum. Weakest checks: " + weak.join(" and ") + ".";
      }
    } else if(wait){
      const miss = [];
      if(p && !p.in_zone) miss.push("price is not inside an entry zone");
      if(conf && conf.points < 0.5 * conf.max) miss.push("M15/M5 have not confirmed");
      if(!miss.length) miss.push("the final checks are not complete");
      why = "Wait: " + dir + " direction is set (D1 and H4 both " + esc(st.D1.bias) + "), but " + miss.join(" and ") + ". Do not enter yet.";
    } else {
      const z = p.zone;
      why = dir + " because D1 and H4 are both " + esc(st.D1.bias) + ", price is inside the " + (z ? esc(z.tf) + " fair value gap " + f(z.bottom) + " to " + f(z.top) : "entry zone") +
        ", M15 and M5 confirm, and the nearest real target pays " + (realT.length ? rOf(realT[0][1]).toFixed(2) : "-") + "R.";
    }

    let h = '<div class="banner ' + cls + '"><div class="big">' + esc(dec) + '</div><div>' + esc(r.symbol) + ' &middot; price ' + f(r.price) +
      ' &middot; score ' + (r.score == null ? "-" : r.score) + ' / 100 (needs 70) &middot; grade ' + esc(r.grade) + '</div></div>';
    h += '<div class="sv"><b>Why:</b> ' + why + '</div>';
    h += '<div class="row">' + ["W1", "D1", "H4", "H1", "M15", "M5"].map(tf =>
      '<span class="chip"><span class="mut">' + tf + '</span> <span class="' + bc(st[tf].bias) + '">' + esc(st[tf].bias) + '</span></span>').join("") + '</div>';

    // ---- order plan ----
    h += '<div class="sh">' + (setup ? "Order plan" : wait ? "Reference plan (NOT READY: do not enter)" : "Order plan") + '</div>';
    if(!p || dec === "NO TRADE"){
      h += '<div class="rec">No entry, stop or targets are given, because the checks failed.</div>';
    } else {
      const z = p.zone, atr15 = r.atrs ? r.atrs.M15 : null;
      const row = (a, b, sub) => '<div class="kv" style="align-items:flex-start"><span>' + a + '</span><span>' + b + (sub ? '<div class="sub">' + sub + '</div>' : '') + '</span></div>';
      h += row("Direction", '<b class="' + (dir === "BUY" ? "pos" : "neg") + '">' + esc(dir) + '</b>',
        "from D1 " + esc(st.D1.bias) + " + H4 " + esc(st.H4.bias));
      h += row("Entry", "<b>" + f(p.entry) + "</b>",
        z ? esc(z.tf) + " fair value gap " + f(z.bottom) + " to " + f(z.top) + ". " + (p.in_zone ? "Price is inside it now." : "Price is not there yet: use a pending order at the zone.")
          : "Current price. No matching fair value gap was found.");
      h += row("Stop loss", '<b class="neg">' + f(p.stop) + '</b>',
        f(riskDist) + " from entry" + (atr15 ? " = " + (riskDist / atr15).toFixed(1) + " x M15 ATR" : "") + ". Beyond the last M15 swing plus 0.5 x ATR.");
      p.targets.forEach((t, i) => {
        const est = String(t[0]).indexOf("estimate") >= 0;
        h += row("Target " + (i + 1), '<b class="pos">' + f(t[1]) + '</b>',
          esc(t[0]) + (est ? " (estimate, not a chart level)" : "") + " &middot; " + rOf(t[1]).toFixed(2) + "R");
      });
      const s = p.size;
      h += row("Size and risk", s && s.ok ? "<b>" + s.lots + " lots</b>" : '<span class="warn">no safe size</span>',
        s && s.ok ? "risk $" + s.risk_amount.toFixed(2) + " (" + p.risk_percent + "% of " + p.balance.toFixed(0) + " USD)"
          : s ? "budget $" + s.risk_amount.toFixed(2) + " is too small; the minimum lot " + s.min_lot + " would risk $" + s.risk_at_min_lot.toFixed(2) : "could not calculate");
    }

    // ---- checks ----
    h += '<div class="sh">Checks</div>';
    const ck = (icon, icls, name, fact, pts) => '<div class="sk"><span class="' + icls + '">' + icon + '</span><div><b>' + name + '</b><div class="fact">' + fact + '</div></div><span class="pts">' + pts + '</span></div>';
    h += ck(dir ? "\u2714" : "\u2718", dir ? "pos" : "neg", "Trend: Daily and 4H agree",
      "D1 " + esc(st.D1.bias) + ", H4 " + esc(st.H4.bias) + (dir ? " &rarr; " + dir : " &rarr; they disagree"), "required");
    comps.forEach(c => {
      const fr = c.max ? c.points / c.max : 0;
      let icon = fr >= 0.7 ? "\u2714" : fr >= 0.35 ? "~" : "\u2718";
      let icls = fr >= 0.7 ? "pos" : fr >= 0.35 ? "warn" : "neg";
      let fact = esc(c.note);
      if(c.key === "structure") fact = "H1 is " + esc(st.H1.bias) + " (" + esc(st.H1.pattern) + ")";
      else if(c.key === "htf") fact = "W1 " + esc(st.W1.bias) + ", D1 " + esc(st.D1.bias) + ", H4 " + esc(st.H4.bias);
      else if(c.key === "entry") fact = p && p.zone ? esc(p.zone.tf) + " fair value gap " + f(p.zone.bottom) + " to " + f(p.zone.top) + "; price " + (p.in_zone ? "inside" : f(Math.abs(r.price - (p.zone.top + p.zone.bottom) / 2)) + " away") : "no matching fair value gap near price";
      else if(c.key === "confirmation") fact = "M15 " + esc(st.M15.bias) + ", M5 " + esc(st.M5.bias) + ", RSI(H1) " + r.rsi_h1.toFixed(0);
      else if(c.key === "news"){ icon = "?"; icls = "mut"; fact = "not verified, 0 points. Check an economic calendar yourself."; }
      h += ck(icon, icls, NAMES[c.key] || esc(c.label), fact, c.points + " / " + c.max);
    });

    h += '<details class="adv"><summary style="cursor:pointer;color:var(--blue);font-size:13px;font-weight:600;margin-top:14px">Strategy details and backtest record (click to open)</summary><div class="sh">Strategy used</div><div class="rec">' + STRATEGY.join("<br>") + '</div>';
    h += '<div class="sh">Strategy record (backtest)</div><div class="rec">' + RECORD.join("<br>") + '</div></details>';
    if(r.invalid && dec !== "NO TRADE") h += '<div class="sh">Invalid if</div><div class="rec">' + esc(r.invalid) + '</div>';
    h += '<div class="rec" style="margin-top:10px">Analysed at ' + new Date(r.now).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hour12: false}) +
      '. News is not verified. This page never places orders: you place any trade yourself in MT5.</div>';
    return h;
  }

  const prev = renderAnalysis;
  renderAnalysis = function(r){
    prev(r);
    const sel = $("lb_sym") ? $("lb_sym").textContent : null;
    if(sel && sel !== "-" && r.symbol !== sel) return;
    try{ $("analysis").innerHTML = build(r); }
    catch(e){ /* keep the previous panel if anything goes wrong */ }
  };
})();
