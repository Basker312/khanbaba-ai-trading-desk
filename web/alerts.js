(function(){
  const $ = id => document.getElementById(id);
  const JH = {"X-Khanbaba": "1", "Content-Type": "application/json"};
  const tabs = document.querySelector(".tabs"), host = document.querySelector(".tabbody");
  if(!tabs || !host){ console.warn("alerts: the tab area was not found"); return; }

  const css = document.createElement("style");
  css.textContent = "#alertpanel .alrow{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0}#alertpanel input{width:130px}#alertpanel #al_note{width:220px}#alertpanel .chips{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}#alertpanel .chips button{font-size:12px;padding:2px 9px}#altoast{position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:150;background:#33280e;border:1px solid var(--yel);border-radius:10px;padding:10px 14px;max-width:560px;box-shadow:0 8px 30px rgba(0,0,0,.6);font-size:13px;line-height:1.5}";
  document.head.appendChild(css);

  const panel = document.createElement("div");
  panel.className = "panel";
  panel.id = "alertpanel";
  panel.style.display = "none";
  panel.innerHTML = '<b>PRICE ALERTS</b> <span class="chip">notice only &middot; never trades</span>' +
    '<div class="rec" style="margin-top:6px">Pick a price level. You get a banner and a beep when it is reached. Checked every few seconds while the dashboard runs; a very quick spike between checks can be missed.</div>' +
    '<div class="alrow">For <b id="al_sym">-</b> &middot; price now <b id="al_now">-</b></div>' +
    '<div class="alrow"><input id="al_price" placeholder="Price level"><input id="al_note" placeholder="Note (optional)"><button id="al_add">Add alert</button></div>' +
    '<div id="al_prev" class="mut" style="font-size:12px"></div><div id="al_msg" class="neg" style="font-size:12px"></div>' +
    '<div class="mut" style="font-size:12px;margin-top:6px">Quick fill (after you press Analyze):</div><div id="al_chips" class="chips"></div>' +
    '<h3 style="color:var(--blue);margin:12px 0 4px">Your alerts</h3><div id="al_list" class="mut">Loading...</div>';
  host.appendChild(panel);
  const btn = document.createElement("button");
  btn.textContent = "Alerts";
  tabs.appendChild(btn);

  tabs.addEventListener("click", e => {
    const b = e.target.closest("button");
    if(!b) return;
    if(b === btn){
      ["analysis", "scan"].forEach(id => { const el = $(id); const p = el && el.closest(".panel"); if(p) p.style.display = "none"; });
      ["journalpanel", "trendpanel"].forEach(id => { const el = $(id); if(el) el.style.display = "none"; });
      panel.style.display = "block";
      tabs.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === btn));
      loadList();
    } else {
      panel.style.display = "none";
      btn.classList.remove("on");
    }
  });

  const sym = () => { const el = $("lb_sym"); const s = el ? el.textContent.trim() : ""; return s && s !== "-" ? s : ""; };
  const KBx = () => window.KB || {};
  const nowBid = () => { const t = KBx().tick; return t ? t.bid : null; };
  const digits = () => { const t = KBx().tick; return t ? t.digits : 5; };
  const fmt = v => Number(v).toFixed(digits());
  const tm = s => s ? new Date(s).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit", hour12: false}) : "-";

  function chipItems(){
    const a = KBx().lastA, out = [];
    if(!a || a.symbol !== sym()) return out;
    const p = a.plan;
    if(p && a.decision !== "NO TRADE"){
      out.push(["Entry", p.entry], ["Stop loss", p.stop]);
      p.targets.forEach((t, i) => out.push(["Target " + (i + 1), t[1]]));
    }
    if(a.prev && a.prev.day){ out.push(["Yesterday high", a.prev.day.high], ["Yesterday low", a.prev.day.low]); }
    if(a.prev && a.prev.week){ out.push(["Last week high", a.prev.week.high], ["Last week low", a.prev.week.low]); }
    const h4 = a.struct && a.struct.H4;
    if(h4){ out.push(["Recent high (4h)", h4.last_high], ["Recent low (4h)", h4.last_low]); }
    return out.filter(x => x[1] != null);
  }
  let chipKey = "";
  function drawChips(){
    const items = chipItems(), key = sym() + "|" + items.map(i => i[0] + i[1]).join(",");
    if(key === chipKey) return;
    chipKey = key;
    $("al_chips").innerHTML = items.length ? items.map((it, i) => '<button data-i="' + i + '">' + esc(it[0]) + ' ' + fmt(it[1]) + '</button>').join("") : '<span class="mut" style="font-size:12px">Analyze this symbol to get one-click levels, or type a price.</span>';
  }
  $("al_chips").addEventListener("click", e => {
    const b = e.target.closest("button[data-i]");
    if(!b) return;
    const it = chipItems()[Number(b.dataset.i)];
    if(it){ $("al_price").value = Number(it[1]).toFixed(digits()); if(!$("al_note").value) $("al_note").value = it[0]; preview(); }
  });

  function preview(){
    const v = parseFloat($("al_price").value), n = nowBid();
    let t = "";
    if(!isNaN(v) && n != null && v !== n) t = "Will fire when the price " + (v > n ? "rises to " : "falls to ") + fmt(v) + " (now " + fmt(n) + ", " + (Math.abs(v - n) / n * 100).toFixed(2) + "% away).";
    $("al_prev").textContent = t;
  }
  $("al_price").addEventListener("input", preview);

  $("al_add").addEventListener("click", async () => {
    const s = sym();
    if(!s){ $("al_msg").textContent = "Choose a symbol first."; return; }
    $("al_msg").textContent = "";
    const res = await fetch("/api/alerts/add", {method: "POST", headers: JH, body: JSON.stringify({symbol: s, price: $("al_price").value, note: $("al_note").value})});
    const j = await res.json();
    if(!res.ok){ $("al_msg").textContent = j.error || "could not add"; return; }
    $("al_price").value = ""; $("al_note").value = ""; $("al_prev").textContent = "";
    loadList();
  });

  let list = [];
  function renderList(){
    if(!list.length){ $("al_list").innerHTML = '<div class="mut" style="font-size:12px">No alerts yet.</div>'; return; }
    let h = '<table><thead><tr><th>Symbol</th><th>Fires when</th><th>Note</th><th>Status</th><th></th></tr></thead><tbody>';
    list.forEach(a => {
      const cond = "price " + (a.op === "above" ? "rises to " : "falls to ") + Number(a.price).toPrecision(8).replace(/\.?0+$/, "");
      let st = '<span class="warn">waiting</span>';
      if(a.status === "triggered") st = '<span class="pos">REACHED ' + tm(a.triggered_at) + ' at ' + Number(a.trigger_price).toPrecision(8).replace(/\.?0+$/, "") + '</span>';
      if(a.status === "cancelled") st = '<span class="mut">cancelled</span>';
      h += '<tr><td><b>' + esc(a.symbol) + '</b></td><td>' + esc(cond) + '</td><td class="mut">' + esc(a.note || "") + '</td><td>' + st + '</td><td>' + (a.status === "active" ? '<button data-c="' + a.id + '" style="font-size:12px;padding:1px 8px">Cancel</button>' : '') + '</td></tr>';
    });
    $("al_list").innerHTML = h + '</tbody></table>';
  }
  $("al_list").addEventListener("click", async e => {
    const b = e.target.closest("button[data-c]");
    if(!b) return;
    await fetch("/api/alerts/cancel", {method: "POST", headers: JH, body: JSON.stringify({id: Number(b.dataset.c)})});
    loadList();
  });

  // ---------- banner and beep for newly reached alerts ----------
  let memSeen = null;
  function beep(){
    try{
      const ac = new (window.AudioContext || window.webkitAudioContext)();
      const o = ac.createOscillator(), g = ac.createGain();
      o.frequency.value = 660; g.gain.value = 0.06;
      o.connect(g); g.connect(ac.destination);
      o.start();
      setTimeout(() => { o.stop(); ac.close(); }, 400);
    }catch(e){}
  }
  function saveSeen(ids){ memSeen = ids; try{ localStorage.setItem("kb_alert_seen", JSON.stringify(ids)); }catch(e){} }
  function checkNew(){
    const trig = list.filter(a => a.status === "triggered"), ids = trig.map(a => a.id);
    let known = null;
    try{ known = JSON.parse(localStorage.getItem("kb_alert_seen") || "null"); }catch(e){ known = null; }
    if(known === null) known = memSeen;
    if(known === null){ saveSeen(ids); return; }
    const fresh = trig.filter(a => known.indexOf(a.id) < 0);
    if(!fresh.length) return;
    saveSeen(ids);
    let el = $("altoast");
    if(!el){ el = document.createElement("div"); el.id = "altoast"; document.body.appendChild(el); }
    el.innerHTML = '<b>PRICE ALERT</b><br>' + fresh.map(a => '<b>' + esc(a.symbol) + '</b> ' + (a.op === "above" ? "rose to" : "fell to") + ' ' + esc(String(Number(a.price).toPrecision(8).replace(/\.?0+$/, ""))) + (a.note ? ' &middot; ' + esc(a.note) : '')).join("<br>") + '<br><button id="altoast_x">Dismiss</button>';
    $("altoast_x").onclick = () => el.remove();
    beep();
  }

  async function loadList(){
    try{
      const res = await fetch("/api/alerts");
      const j = await res.json();
      if(!res.ok) throw new Error(j.error || "error");
      list = j.alerts || [];
      renderList();
      checkNew();
    }catch(e){ $("al_list").innerHTML = '<div class="neg">Alerts error: ' + esc(e.message) + '</div>'; }
  }

  function tick(){
    const s = sym();
    $("al_sym").textContent = s || "-";
    const n = nowBid();
    $("al_now").textContent = n != null ? fmt(n) : "-";
    drawChips();
  }
  tick(); loadList();
  setInterval(tick, 1000);
  setInterval(loadList, 3000);
})();
