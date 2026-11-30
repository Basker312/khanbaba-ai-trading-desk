(function(){
  const $ = id => document.getElementById(id);
  const TFS = ["M5","M15","H1","H4","D1"];
  const KS = [20, 50, 200];
  let chart = null, candle = null, lines = [];
  const ser = {};
  let curSym = null, curTF = "M15", lastA = null, token = 0;
  const live = {t: null, prev: {}, cur: {}};

  function tzOffset(){ return -new Date().getTimezoneOffset() * 60; }

  function buildButtons(){
    $("tfbtns").innerHTML = TFS.map(t => '<button data-tf="' + t + '" class="' + (t === curTF ? "on" : "") + '">' + t + '</button>').join("");
  }
  $("tfbtns").addEventListener("click", e => {
    const b = e.target.closest("button[data-tf]");
    if(!b) return;
    curTF = b.dataset.tf; buildButtons();
    if(curSym) loadChart();
  });
  buildButtons();

  function ensureChart(){
    if(chart) return true;
    if(typeof LightweightCharts === "undefined"){
      $("chartmsg").textContent = "Chart library could not load. It needs an internet connection to download once per page load.";
      return false;
    }
    const box = $("chartbox");
    chart = LightweightCharts.createChart(box, {
      width: box.clientWidth, height: Math.max(110, box.clientHeight || 420),
      layout: {background: {type: "solid", color: "#0d1524"}, textColor: "#7d8fae"},
      grid: {vertLines: {color: "#14213a"}, horzLines: {color: "#14213a"}},
      timeScale: {timeVisible: true, secondsVisible: false, borderColor: "#1b2a45"},
      rightPriceScale: {borderColor: "#1b2a45"}
    });
    candle = chart.addCandlestickSeries({
      upColor: "#2dd4a0", downColor: "#fb7185",
      borderUpColor: "#2dd4a0", borderDownColor: "#fb7185",
      wickUpColor: "#2dd4a0", wickDownColor: "#fb7185"
    });
    const ls = c => chart.addLineSeries({color: c, lineWidth: 1, priceLineVisible: false, lastValueVisible: false});
    ser[20] = ls("#58a6ff"); ser[50] = ls("#d29922"); ser[200] = ls("#e6edf3");
    new ResizeObserver(() => chart.applyOptions({width: box.clientWidth, height: Math.max(110, box.clientHeight)})).observe(box);
    return true;
  }

  function clearLines(){
    if(!candle) { lines = []; return; }
    lines.forEach(l => { try{ candle.removePriceLine(l); }catch(e){} });
    lines = [];
  }
  let pend = [], range = null;
  function add(price, color, title, style){
    if(price == null || isNaN(price)) return;
    pend.push({price: price, color: color, title: title, style: style});
  }
  function flush(){
    const list = pend.slice().sort((a, b) => a.price - b.price);
    pend = [];
    const hpx = Math.max(120, ($("chartbox") || {}).clientHeight || 300);
    const gap = range ? (range.hi - range.lo) * 26 / hpx : 0;
    const groups = [];
    list.forEach(l => {
      const g = groups[groups.length - 1];
      if(g && l.price - g.last <= gap){ g.items.push(l); g.last = l.price; } else groups.push({items: [l], last: l.price});
    });
    groups.forEach(g => {
      const dg = window.__dg || 2; const titles = g.items.length > 1 ? g.items.map(x => x.title + " " + Number(x.price).toFixed(dg)).join(" + ") : g.items[0].title;
      g.items.forEach((x, i) => {
        lines.push(candle.createPriceLine({price: x.price, color: x.color, lineWidth: 1, lineStyle: x.style == null ? 2 : x.style, axisLabelVisible: i === 0, title: i === 0 ? titles : ""}));
      });
    });
  }
  function add_old(price, color, title, style){
    if(price == null || isNaN(price)) return;
    lines.push(candle.createPriceLine({
      price: price, color: color, lineWidth: 1,
      lineStyle: style == null ? 2 : style, axisLabelVisible: true, title: title
    }));
  }

  function drawLevels(){
    drawLevelsInner();
    flush();
  }
  function drawLevelsInner(){
    if(!candle) return;
    clearLines();
    const r = lastA;
    if(!r || r.symbol !== curSym) return;
    const P = "#a371f7", O = "#f0883e", B = "#58a6ff", G = "#2dd4a0", R = "#fb7185", Y = "#d29922";
    if(r.prev && r.prev.day){ add(r.prev.day.high, P, "Yesterday high"); add(r.prev.day.low, P, "Yesterday low"); }
    if(r.prev && r.prev.week){ add(r.prev.week.high, P, "Last week high"); add(r.prev.week.low, P, "Last week low"); }
    const h4 = r.struct && r.struct.H4;
    if(h4){ add(h4.last_high, O, "Recent high (4h)", 1); add(h4.last_low, B, "Recent low (4h)", 1); }
    const p = (r.decision === "NO TRADE") ? null : r.plan;
    if(p){
      if(p.zone){ add(p.zone.top, Y, "Entry zone top"); add(p.zone.bottom, Y, "Entry zone bottom"); }
      add(p.entry, "#e6edf3", "Entry", 0);
      add(p.stop, R, "Stop", 0);
      p.targets.forEach((t, i) => add(t[1], G, "TP" + (i + 1) + " " + t[0], 0));
    }
  }

  async function loadChart(){
    if(!curSym || !ensureChart()) return;
    const my = ++token;
    live.t = null;
    $("charttitle").textContent = curSym + " \u00b7 " + curTF;
    $("chartmsg").textContent = "Loading chart...";
    try{
      const res = await fetch("/api/candles/" + encodeURIComponent(curSym) + "/" + curTF);
      const j = await res.json();
      if(my !== token) return;
      if(!res.ok) throw new Error(j.error || "error");
      const off = tzOffset();
      const sh = a => a.map(x => Object.assign({}, x, {time: x.time + off}));
      const d = j.digits; window.__dg = d;
      candle.applyOptions({priceFormat: {type: "price", precision: d, minMove: 1 / Math.pow(10, d)}});
      candle.setData(sh(j.candles));
      KS.forEach(k => ser[k].setData(sh(j["ema" + k])));
      const n = j.candles.length;
      chart.timeScale().setVisibleLogicalRange({from: Math.max(0, n - 120), to: n + 8});
      { const rc = j.candles.slice(-120); range = {lo: Math.min.apply(null, rc.map(x => x.low)), hi: Math.max.apply(null, rc.map(x => x.high))}; }
      // state for live updates: the last candle is the one still forming
      const lastC = j.candles[n - 1];
      live.t = lastC.time;
      KS.forEach(k => {
        const arr = j["ema" + k];
        if(!arr.length) return;
        const a = 2 / (k + 1), cv = arr[arr.length - 1].value;
        live.cur[k] = cv;
        live.prev[k] = (cv - a * lastC.close) / (1 - a);
      });
      $("chartmsg").textContent = "";
      drawLevels();
    }catch(e){
      if(my === token) $("chartmsg").textContent = "Chart error: " + e.message;
    }
  }

  function applyLive(j){
    if(!candle || live.t == null || j.symbol !== curSym || j.tf !== curTF) return;
    const off = tzOffset();
    j.candles.forEach(c => {
      if(c.time < live.t) return;
      if(c.time > live.t){
        KS.forEach(k => { live.prev[k] = live.cur[k]; });
        live.t = c.time;
      }
      candle.update({time: c.time + off, open: c.open, high: c.high, low: c.low, close: c.close});
      KS.forEach(k => {
        const a = 2 / (k + 1);
        const v = a * c.close + (1 - a) * live.prev[k];
        live.cur[k] = v;
        ser[k].update({time: c.time + off, value: v});
      });
    });
  }

  function setSymbol(sym){
    if(!sym || sym === curSym) return;
    curSym = sym; lastA = null;
    clearLines();
    loadChart();
  }

  const origRender = renderAnalysis;
  renderAnalysis = function(r){
    origRender(r);
    if(r.symbol === curSym){ lastA = r; drawLevels(); }
  };
  const origAnalyze = analyze;
  analyze = function(sym){
    sym = (sym || "").trim().toUpperCase();
    if(!sym) return;
    setSymbol(sym);
    return origAnalyze(sym);
  };

  window.KBChart = {fit: function(){ const b = $("chartbox"); if(chart && b){ chart.resize(Math.max(100, b.clientWidth), Math.max(110, b.clientHeight)); } }, setSymbol: setSymbol, symbol: () => curSym, tf: () => curTF, applyLive: applyLive};
})();
