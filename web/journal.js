(function(){
  const $ = id => document.getElementById(id);
  const JH = {"X-Khanbaba": "1", "Content-Type": "application/json"};
  let lastA = null, trades = [];
  function tidy(x){ return x == null ? "" : parseFloat(Number(x).toPrecision(10)); }

  const css = document.createElement("style");
  css.textContent = ".jgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:6px;margin-top:8px}.jgrid input,.jgrid select{width:100%}.jcards{display:grid;grid-template-columns:repeat(auto-fit,minmax(115px,1fr));gap:8px;margin-bottom:8px}.jcard{border:1px solid var(--line);border-radius:6px;padding:8px}.jcard span{display:block;color:var(--mut);font-size:11px;text-transform:uppercase}.jcard b{font-size:18px}.jbtn{font-size:12px;padding:2px 7px;margin-right:4px}";
  document.head.appendChild(css);

  const origRender = renderAnalysis;
  renderAnalysis = function(r){ origRender(r); lastA = r; };

  $("jform").innerHTML =
    '<div class="jgrid">' +
    '<input id="j_symbol" placeholder="Symbol">' +
    '<select id="j_dir"><option>BUY</option><option>SELL</option></select>' +
    '<input id="j_entry" placeholder="Entry">' +
    '<input id="j_stop" placeholder="Stop loss">' +
    '<input id="j_tp1" placeholder="TP1">' +
    '<input id="j_tp2" placeholder="TP2">' +
    '<input id="j_tp3" placeholder="TP3">' +
    '<input id="j_risk" placeholder="Risk %" value="0.5">' +
    '<input id="j_lots" placeholder="Lots">' +
    '<select id="j_source"><option value="demo_manual">demo (I placed it)</option><option value="paper">paper (no order)</option><option value="simulated">simulated</option></select>' +
    '<select id="j_session"><option>Asian</option><option>London</option><option>New York</option><option>Overlap</option><option>Other</option></select>' +
    '<input id="j_setup" placeholder="Setup / reason">' +
    '<input id="j_notes" placeholder="Notes">' +
    '</div>' +
    '<div class="form"><button id="j_fill">Fill from current analysis</button><button id="j_add">Add trade to journal</button></div>' +
    '<div id="j_msg" class="neg" style="font-size:12px;margin-top:4px"></div>';

  function fillFromAnalysis(){
    const r = lastA;
    if(!r || !r.plan || r.decision === "NO TRADE"){ $("j_msg").textContent = "There is no trade plan to copy: the decision is NO TRADE, or nothing is analyzed yet."; return; }
    const p = r.plan;
    $("j_symbol").value = r.symbol;
    $("j_dir").value = p.direction;
    $("j_entry").value = p.entry;
    $("j_stop").value = p.stop;
    ["j_tp1","j_tp2","j_tp3"].forEach((id, i) => { $(id).value = p.targets[i] ? p.targets[i][1] : ""; });
    $("j_risk").value = p.risk_percent;
    $("j_lots").value = p.size && p.size.ok ? p.size.lots : "";
    $("j_setup").value = "score " + (r.score == null ? "-" : r.score) + " grade " + r.grade + " decision " + r.decision;
    const ses = (r.active_sessions || []).filter(s => ["Asian","London","New York"].includes(s));
    $("j_session").value = r.overlap ? "Overlap" : (ses[0] || "Other");
    $("j_msg").textContent = "";
  }

  async function addTrade(){
    const body = {
      symbol: $("j_symbol").value, direction: $("j_dir").value, entry: $("j_entry").value, stop: $("j_stop").value,
      tp1: $("j_tp1").value, tp2: $("j_tp2").value, tp3: $("j_tp3").value, risk_pct: $("j_risk").value,
      lots: $("j_lots").value, source: $("j_source").value, session: $("j_session").value,
      setup: $("j_setup").value, notes: $("j_notes").value
    };
    const res = await fetch("/api/journal/add", {method: "POST", headers: JH, body: JSON.stringify(body)});
    const j = await res.json();
    if(!res.ok){ $("j_msg").textContent = j.error || "failed"; return; }
    $("j_msg").textContent = "";
    ["j_entry","j_stop","j_tp1","j_tp2","j_tp3","j_lots","j_setup","j_notes"].forEach(id => { $(id).value = ""; });
    load();
  }
  $("j_fill").onclick = fillFromAnalysis;
  $("j_add").onclick = addTrade;

  function fmtPF(a){ return a.profit_factor == null ? (a.total_r > 0 ? "no losses" : "-") : a.profit_factor.toFixed(2); }
  function card(label, val){ return '<div class="jcard"><span>' + label + '</span><b>' + val + '</b></div>'; }
  function groupTable(title, g){
    const keys = Object.keys(g || {});
    if(!keys.length) return "";
    return '<h3>' + title + '</h3><table><thead><tr><th></th><th>Trades</th><th>Win %</th><th>Avg R</th><th>PF</th><th>Total R</th></tr></thead><tbody>' +
      keys.map(k => { const a = g[k]; return '<tr><td>' + esc(k) + '</td><td>' + a.n + '</td><td>' + a.win_rate.toFixed(0) + '%</td><td class="' + (a.avg_r >= 0 ? "pos" : "neg") + '">' + a.avg_r.toFixed(2) + '</td><td>' + fmtPF(a) + '</td><td>' + a.total_r.toFixed(1) + '</td></tr>'; }).join("") +
      '</tbody></table>';
  }

  function renderStats(s){
    const o = s.overall;
    let h = "";
    if(!o){
      h = '<div class="mut">No closed trades yet. ' + s.open + ' open.</div>';
    } else {
      h = '<div class="jcards">' + card("Closed trades", o.n) + card("Open", s.open) + card("Win rate", o.win_rate.toFixed(0) + "%") +
        card("Average R", '<span class="' + (o.avg_r >= 0 ? "pos" : "neg") + '" style="display:inline;font-size:18px;text-transform:none;color:inherit">' + o.avg_r.toFixed(2) + "</span>") +
        card("Profit factor", fmtPF(o)) + card("Total R", o.total_r.toFixed(1)) + card("Max drawdown", o.max_drawdown_r.toFixed(1) + "R") + '</div>';
      if(o.n < 100) h += '<div class="warn" style="font-size:12px">Only ' + o.n + ' closed trades. Under about 100, these numbers are mostly luck. Keep logging honestly.</div>';
      h += groupTable("By symbol", s.by_symbol) + groupTable("By session", s.by_session) + groupTable("By source (kept separate on purpose)", s.by_source);
    }
    $("jstats").innerHTML = h;
  }

  function renderTable(){
    if(!trades.length){ $("jtable").innerHTML = '<div class="mut" style="margin-top:8px">No trades logged yet.</div>'; return; }
    $("jtable").innerHTML = '<table style="margin-top:10px"><thead><tr><th>#</th><th>Date</th><th>Symbol</th><th>Dir</th><th>Entry</th><th>Stop</th><th>Source</th><th>Result</th><th></th></tr></thead><tbody>' +
      trades.map(t => {
        const res = t.status === "open" ? '<span class="warn">open</span>' : '<span class="' + (t.result_r >= 0 ? "pos" : "neg") + '">' + t.result_r.toFixed(2) + 'R</span>';
        const acts = (t.status === "open" ? '<button class="jbtn" data-act="close" data-id="' + t.id + '">Close</button>' : '') +
          '<button class="jbtn" data-act="shot" data-id="' + t.id + '">Shot</button>' +
          (t.screenshot ? '<a class="jbtn" href="/api/journal/shot/' + t.id + '" target="_blank" style="color:var(--blue)">view</a>' : '') +
          '<button class="jbtn" data-act="del" data-id="' + t.id + '">Del</button>';
        return '<tr title="' + esc(t.setup || "") + '"><td>' + t.id + '</td><td class="mut">' + esc((t.created_at || "").slice(0, 16).replace("T", " ")) + '</td><td><b>' + esc(t.symbol) + '</b></td><td class="' + (t.direction === "BUY" ? "pos" : "neg") + '">' + esc(t.direction) + '</td><td>' + tidy(t.entry) + '</td><td>' + tidy(t.stop) + '</td><td class="mut">' + esc(t.source) + '</td><td>' + res + '</td><td>' + acts + '</td></tr>';
      }).join("") + '</tbody></table>';
  }

  $("jtable").addEventListener("click", async e => {
    const b = e.target.closest("button[data-act]");
    if(!b) return;
    const id = Number(b.dataset.id);
    const t = trades.find(x => x.id === id);
    if(b.dataset.act === "del"){
      if(confirm("Delete trade #" + id + " permanently?")){ await fetch("/api/journal/delete", {method: "POST", headers: JH, body: JSON.stringify({id})}); load(); }
    } else if(b.dataset.act === "close"){
      const px = prompt("Exit price for " + t.symbol + " " + t.direction + " (entry " + t.entry + ", stop " + t.stop + ")?");
      if(px === null || px === "") return;
      const notes = prompt("Notes about this trade (optional):") || "";
      const mistakes = prompt("Any mistakes? (optional):") || "";
      const res = await fetch("/api/journal/close", {method: "POST", headers: JH, body: JSON.stringify({id, exit_price: px, notes, mistakes})});
      const j = await res.json();
      if(!res.ok) alert(j.error || "failed");
      load();
    } else if(b.dataset.act === "shot"){
      const inp = document.createElement("input");
      inp.type = "file"; inp.accept = "image/png,image/jpeg";
      inp.onchange = async () => {
        const f = inp.files[0];
        if(!f) return;
        const buf = await f.arrayBuffer();
        const res = await fetch("/api/journal/shot/" + id, {method: "POST", headers: {"X-Khanbaba": "1", "Content-Type": "application/octet-stream"}, body: buf});
        const j = await res.json();
        if(!res.ok) alert(j.error || "upload failed");
        load();
      };
      inp.click();
    }
  });

  async function load(){
    try{
      const res = await fetch("/api/journal");
      const j = await res.json();
      trades = j.trades || [];
      renderStats(j.stats);
      renderTable();
    }catch(e){ $("jstats").innerHTML = '<div class="neg">Journal error: ' + esc(e.message) + '</div>'; }
  }
  window.__journalReload = load;
  load();
})();
