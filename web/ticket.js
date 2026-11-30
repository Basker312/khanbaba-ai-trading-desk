(function(){
  const $ = id => document.getElementById(id);
  const JH = {"X-Khanbaba": "1", "Content-Type": "application/json"};
  let cur = null;

  const css = document.createElement("style");
  css.textContent = ".tk{border:1px solid var(--line);border-radius:8px;padding:10px 12px}.tk.ready{border-color:var(--green)}.tk.notready{border-color:var(--yel)}.tk h3{margin:0 0 6px}.tkrow{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:5px 0;border-bottom:1px solid var(--line)}.tkrow span:first-child{color:var(--mut)}.tkrow b{font-size:15px;font-variant-numeric:tabular-nums}.tkcopy{font-size:12px;padding:1px 8px;margin-left:8px}.tkwarn{margin:8px 0;font-size:13px}";
  document.head.appendChild(css);

  function row(label, text, copyVal){
    const cp = copyVal == null ? "" : '<button class="tkcopy" data-copy="' + esc(String(copyVal)) + '">Copy</button>';
    return '<div class="tkrow"><span>' + label + '</span><span><b>' + text + '</b>' + cp + '</span></div>';
  }

  function newsLine(r){
    const n = r.news_status;
    if(!n || n.level === "NOT VERIFIED") return "check an economic calendar yourself: news is NOT verified right now";
    return "news: " + esc(n.text);
  }
  function render(r){
    cur = r;
    const box = $("ticketbody");
    const p = r.plan, dec = r.decision, d = r.digits;
    const f = v => Number(v).toFixed(d);
    if(!p || dec === "NO TRADE"){
      const why = (r.blockers && r.blockers.length) ? r.blockers.map(b => "<div>- " + esc(b) + "</div>").join("") : "<div>The score is below the minimum, or direction is unclear.</div>";
      box.innerHTML = '<div class="tk"><h3>' + esc(r.symbol) + ': no ticket</h3><div class="mut">The decision is NO TRADE. Nothing to enter.</div><div class="warn tkwarn">' + why + '</div></div>';
      return;
    }
    const ready = dec.indexOf("SETUP") >= 0;
    const buy = p.direction === "BUY";
    const away = p.zone && !p.in_zone;
    const typ = away ? (buy ? "Pending order: Buy Limit" : "Pending order: Sell Limit") : (buy ? "Buy by Market (market execution)" : "Sell by Market (market execution)");
    const ageMin = Math.max(0, Math.round((Date.now() - new Date(r.now)) / 60000));
    const s = p.size;
    let lotsTxt, lotsCopy = null, riskTxt = "";
    if(s && s.ok){
      lotsTxt = s.lots + " lots"; lotsCopy = s.lots;
      riskTxt = "$" + s.risk_amount.toFixed(2) + " (" + p.risk_percent + "% of " + p.balance.toFixed(0) + " USD)";
    } else if(s){
      const pct = s.risk_at_min_lot / p.balance * 100;
      lotsTxt = '<span class="warn">no safe size</span>';
      riskTxt = '<span class="warn">Budget $' + s.risk_amount.toFixed(2) + ' is too small. The minimum lot ' + s.min_lot + ' would risk $' + s.risk_at_min_lot.toFixed(2) + ' (' + pct.toFixed(2) + '% of balance). Skip it, or accept that larger risk on purpose.</span>';
    } else {
      lotsTxt = '<span class="warn">could not calculate</span>';
    }
    let h = '<div class="tk ' + (ready ? "ready" : "notready") + '">';
    h += '<h3>' + (ready ? '<span class="pos">READY</span>' : '<span class="warn">NOT READY: waiting for confirmation</span>') + ' &middot; ' + esc(r.symbol) + ' ' + esc(p.direction) + '</h3>';
    if(!ready) h += '<div class="warn tkwarn">The checks have not all passed (price may not be in the entry zone, or the lower timeframes have not confirmed). This is a reference plan only.</div>';
    h += '<div id="tkage" class="' + (ageMin > 5 ? "neg" : "mut") + '" style="font-size:12px;margin-bottom:6px">Analysis is ' + ageMin + ' min old' + (ageMin > 5 ? ": run it again before placing anything." : ".") + '</div>';
    h += row("Order type", esc(typ));
    h += row("Symbol", esc(r.symbol), r.symbol);
    h += row(away ? "Price (pending)" : "Reference price", f(p.entry), f(p.entry));
    h += row("Volume (lots)", lotsTxt, lotsCopy);
    h += row("Stop loss", '<span class="neg">' + f(p.stop) + '</span>', f(p.stop));
    p.targets.forEach((t, i) => {
      const est = String(t[0]).indexOf("estimate") >= 0 ? " (estimate, not a chart level)" : "";
      const R = (Math.abs(t[1] - p.entry) / Math.abs(p.entry - p.stop)).toFixed(2);
      h += row("Take profit " + (i + 1), '<span class="pos">' + f(t[1]) + '</span> <span class="mut" style="font-size:12px;font-weight:400">' + esc(t[0]) + est + ' &middot; ' + R + 'R</span>', f(t[1]));
    });
    if(riskTxt) h += row("Risk", riskTxt);
    h += '<div class="note">MT5 accepts one take profit per order. Enter TP1, TP2, or TP3 as the take profit, or close part of the trade by hand as price reaches each level.</div>';
    h += '<div class="note"><b>Before you click:</b> (1) ' + newsLine(r) + '; (2) make sure you are on the DEMO account; (3) type the stop loss and volume exactly as shown; (4) this page never places the order. You click Buy or Sell in MT5 yourself.</div>';
    h += '<div class="form"><button id="tk_log">I placed it in MT5: log it in my journal</button></div><div id="tk_msg" style="font-size:12px;margin-top:4px"></div></div>';
    box.innerHTML = h;
  }

  $("ticketbody").addEventListener("click", async e => {
    const c = e.target.closest("button[data-copy]");
    if(c){
      const v = c.dataset.copy;
      try{ await navigator.clipboard.writeText(v); c.textContent = "Copied"; setTimeout(() => { c.textContent = "Copy"; }, 1200); }
      catch(err){ prompt("Copy this value:", v); }
      return;
    }
    const b = e.target.closest("#tk_log");
    if(b && cur && cur.plan){
      const r = cur, p = r.plan;
      const ses = (r.active_sessions || []).filter(x => ["Asian","London","New York"].indexOf(x) >= 0);
      const body = {symbol: r.symbol, direction: p.direction, entry: p.entry, stop: p.stop,
        tp1: p.targets[0] ? p.targets[0][1] : "", tp2: p.targets[1] ? p.targets[1][1] : "", tp3: p.targets[2] ? p.targets[2][1] : "",
        risk_pct: p.risk_percent, lots: (p.size && p.size.ok) ? p.size.lots : "",
        source: "demo_manual", session: r.overlap ? "Overlap" : (ses[0] || "Other"),
        setup: "ticket: score " + (r.score == null ? "-" : r.score) + " grade " + r.grade + " decision " + r.decision, notes: "logged from trade ticket"};
      b.disabled = true;
      const res = await fetch("/api/journal/add", {method: "POST", headers: JH, body: JSON.stringify(body)});
      const j = await res.json();
      const m = $("tk_msg");
      if(res.ok){
        m.className = "pos";
        m.textContent = "Logged as trade #" + j.id + ". Close it in the journal with the exit price when it ends.";
        if(window.__journalReload) window.__journalReload();
      } else {
        b.disabled = false; m.className = "neg"; m.textContent = j.error || "could not log";
      }
    }
  });

  const prev = renderAnalysis;
  renderAnalysis = function(r){ prev(r); render(r); };

  setInterval(() => {
    if(!cur) return;
    const el = $("tkage");
    if(!el) return;
    const m = Math.max(0, Math.round((Date.now() - new Date(cur.now)) / 60000));
    el.className = m > 5 ? "neg" : "mut";
    el.textContent = "Analysis is " + m + " min old" + (m > 5 ? ": run it again before placing anything." : ".");
  }, 30000);
})();
