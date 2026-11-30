(function(){
  "use strict";
  const D = window.DESK, $ = D.$;
  const OVL = [["ema", "EMA"], ["vwap", "VWAP"], ["volume", "Vol"], ["rsi", "RSI"], ["levels", "Levels"], ["plan", "Entry/SL/TP"], ["liq", "Liquidity"], ["fvg", "FVG"], ["ob", "OB"]];
  const DEF = {ema: true, vwap: false, volume: true, rsi: true, levels: true, plan: true, liq: false, fvg: false, ob: false};
  const ov = () => Object.assign({}, DEF, D.store.get("overlays", {}));
  const KS = [20, 50, 200];
  const EMA_COL = {20: "#35BDF2", 50: "#F4B942", 200: "#E8EEF8"};
  let main = null, rch = null, candle = null, vol = null, vw = null, rs = null, ema = {};
  let lines = [], pend = [], range = null, data = null, token = 0, liveBusy = false, syncing = false;
  const live = {t: null, prev: {}, cur: {}};
  const off = () => -new Date().getTimezoneOffset() * 60;

  function buildBar(){
    const o = ov();
    $("ovbar").innerHTML = OVL.map(x => '<button data-ov="' + x[0] + '" class="' + (o[x[0]] ? "on" : "") + '">' + x[1] + '</button>').join("") +
      '<span class="grow"></span><button id="btn_full" title="Full screen (Esc to leave)">Full</button>';
  }
  $("ovbar").addEventListener("click", e => {
    const b = e.target.closest("button");
    if(!b) return;
    if(b.id === "btn_full"){ $("chartcard").classList.toggle("full"); setTimeout(resize, 60); return; }
    const k = b.dataset.ov;
    if(!k) return;
    const o = ov(); o[k] = !o[k]; D.store.set("overlays", o); buildBar();
    if(data) paint(false);
  });
  document.addEventListener("keydown", e => { if(e.key === "Escape" && $("chartcard").classList.contains("full")){ $("chartcard").classList.remove("full"); setTimeout(resize, 60); } });

  function ensure(){
    if(main) return true;
    if(typeof LightweightCharts === "undefined"){ $("chartmsg").textContent = "The chart library could not load (it needs an internet connection)."; return false; }
    const box = $("cbox"), rbox = $("rbox");
    const common = {layout: {background: {type: "solid", color: "#111D30"}, textColor: "#93A4BD"}, grid: {vertLines: {color: "#17263D"}, horzLines: {color: "#17263D"}}, rightPriceScale: {borderColor: "#263750"}};
    main = LightweightCharts.createChart(box, Object.assign({width: Math.max(100, box.clientWidth), height: Math.max(100, box.clientHeight)}, common, {timeScale: {timeVisible: true, secondsVisible: false, borderColor: "#263750"}}));
    candle = main.addCandlestickSeries({upColor: "#20C997", downColor: "#F16F7B", borderUpColor: "#20C997", borderDownColor: "#F16F7B", wickUpColor: "#20C997", wickDownColor: "#F16F7B"});
    candle.priceScale().applyOptions({scaleMargins: {top: 0.08, bottom: 0.22}});
    vol = main.addHistogramSeries({priceFormat: {type: "volume"}, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false});
    main.priceScale("vol").applyOptions({scaleMargins: {top: 0.82, bottom: 0}});
    const ls = c => main.addLineSeries({color: c, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false});
    KS.forEach(k => { ema[k] = ls(EMA_COL[k]); });
    vw = ls("#B38CF2");
    rch = LightweightCharts.createChart(rbox, Object.assign({width: Math.max(100, rbox.clientWidth), height: Math.max(40, rbox.clientHeight)}, common, {timeScale: {visible: false, borderColor: "#263750"}}));
    rs = rch.addLineSeries({color: "#B38CF2", lineWidth: 1, priceLineVisible: false, lastValueVisible: true});
    [70, 30].forEach(p => rs.createPriceLine({price: p, color: "#44546e", lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: ""}));
    main.timeScale().subscribeVisibleLogicalRangeChange(r => { if(r && !syncing){ syncing = true; try{ rch.timeScale().setVisibleLogicalRange(r); }catch(e){} syncing = false; } });
    rch.timeScale().subscribeVisibleLogicalRangeChange(r => { if(r && !syncing){ syncing = true; try{ main.timeScale().setVisibleLogicalRange(r); }catch(e){} syncing = false; } });
    main.subscribeCrosshairMove(p => legend(p && p.time ? p : null));
    let raf = 0;
    new ResizeObserver(() => { cancelAnimationFrame(raf); raf = requestAnimationFrame(resize); }).observe($("cwrap"));
    D.chartApi = {main: main, candle: candle, off: off};
    D.emit("chart-ready");
    return true;
  }
  function resize(){
    if(!main) return;
    const b = $("cbox"), r = $("rbox");
    main.applyOptions({width: Math.max(100, b.clientWidth), height: Math.max(70, b.clientHeight)});
    candle.priceScale().applyOptions({scaleMargins: {top: Math.min(0.32, 46 / Math.max(70, b.clientHeight)), bottom: 0.2}});
    if(rch && $("rwrap").style.display !== "none") rch.applyOptions({width: Math.max(100, r.clientWidth), height: Math.max(40, r.clientHeight)});
  }

  function legend(p){
    const el = $("clegend");
    if(!data || !data.candles.length){ el.innerHTML = ""; return; }
    let bar = null; const e = {};
    if(p && p.seriesData){
      bar = p.seriesData.get(candle);
      KS.forEach(k => { const v = p.seriesData.get(ema[k]); e[k] = v ? v.value : null; });
    }
    if(!bar){
      const c = data.candles[data.candles.length - 1];
      bar = {open: c.open, high: c.high, low: c.low, close: c.close};
      KS.forEach(k => { const a = data["ema" + k]; e[k] = a && a.length ? a[a.length - 1].value : null; });
    }
    const d = data.digits, chg = bar.close - bar.open, pct = bar.open ? chg / bar.open * 100 : 0, cls = chg >= 0 ? "pos" : "neg", n = v => D.num(v, d);
    const em = ov().ema ? KS.map(k => '<span style="color:' + EMA_COL[k] + '">EMA ' + k + ' ' + (e[k] == null ? "-" : n(e[k])) + '</span>').join(" &nbsp; ") : "";
    el.innerHTML = '<b>' + D.esc(D.sym) + '</b> &middot; ' + D.esc(D.tf) + ' &middot; Exness &nbsp; O <span class="' + cls + '">' + n(bar.open) + '</span> H <span class="' + cls + '">' + n(bar.high) + '</span> L <span class="' + cls + '">' + n(bar.low) + '</span> C <span class="' + cls + '">' + n(bar.close) + '</span> <span class="' + cls + '">' + (chg >= 0 ? "+" : "") + n(chg) + ' (' + pct.toFixed(2) + '%)</span><br>' + em;
  }

  function full(arr, sh){
    const m = {};
    (arr || []).forEach(p => { m[p.time] = p.value; });
    return data.candles.map(c => m[c.time] != null ? {time: sh(c.time), value: m[c.time]} : {time: sh(c.time)});
  }

  function paint(fit){
    const o = ov(), d = data.digits, sh = x => x + off();
    const keep = !fit && main.timeScale().getVisibleLogicalRange();
    candle.applyOptions({priceFormat: {type: "price", precision: d, minMove: 1 / Math.pow(10, d)}});
    candle.setData(data.candles.map(c => ({time: sh(c.time), open: c.open, high: c.high, low: c.low, close: c.close})));
    KS.forEach(k => ema[k].setData(o.ema ? data["ema" + k].map(p => ({time: sh(p.time), value: p.value})) : []));
    vw.setData(o.vwap && ["D1", "W1"].indexOf(D.tf) < 0 ? full(data.vwap, sh) : []);
    vol.setData(o.volume ? (data.volume || []).map(v => ({time: sh(v.time), value: v.value, color: v.up ? "rgba(32,201,151,.45)" : "rgba(241,111,123,.45)"})) : []);
    rs.setData(o.rsi ? full(data.rsi, sh) : []);
    $("rwrap").style.display = o.rsi ? "block" : "none";
    resize();
    const n = data.candles.length;
    if(fit) main.timeScale().setVisibleLogicalRange({from: Math.max(0, n - 110), to: n + 6});
    else if(keep) main.timeScale().setVisibleLogicalRange(keep);
    const lc = data.candles[n - 1];
    live.t = lc.time;
    KS.forEach(k => {
      const a = data["ema" + k];
      if(!a || !a.length) return;
      const al = 2 / (k + 1), cv = a[a.length - 1].value;
      live.cur[k] = cv;
      live.prev[k] = (cv - al * lc.close) / (1 - al);
    });
    const rc = data.candles.slice(-110);
    range = {lo: Math.min.apply(null, rc.map(x => x.low)), hi: Math.max.apply(null, rc.map(x => x.high))};
    drawLevels();
    legend(null);
    D.emit("chart-paint");
  }

  function clearLines(){ lines.forEach(l => { try{ candle.removePriceLine(l); }catch(e){} }); lines = []; pend = []; }
  function add(price, color, title, style){ if(price != null && !isNaN(price)) pend.push({price: price, color: color, title: title, style: style}); }
  function flush(){
    const list = pend.slice().sort((a, b) => a.price - b.price);
    pend = [];
    const hpx = Math.max(120, $("cbox").clientHeight || 300);
    const gap = range ? (range.hi - range.lo) * 24 / hpx : 0;
    const groups = [];
    list.forEach(l => { const g = groups[groups.length - 1]; if(g && l.price - g.last <= gap){ g.items.push(l); g.last = l.price; } else groups.push({items: [l], last: l.price}); });
    groups.forEach(g => {
      const dg = data ? data.digits : 2, small = ($("cbox").clientHeight || 300) < 300;
      const SH = {"Yesterday high": "PDH", "Yesterday low": "PDL", "Last week high": "PWH", "Last week low": "PWL", "Recent high (4h)": "H4 high", "Recent low (4h)": "H4 low"};
      const nm = x => small ? (SH[x.title] || x.title) : x.title;
      const titles = g.items.length > 1 ? g.items.map(x => small ? nm(x) : nm(x) + " " + Number(x.price).toFixed(dg)).join(" + ") : nm(g.items[0]);
      g.items.forEach((x, i) => { lines.push(candle.createPriceLine({price: x.price, color: x.color, lineWidth: 1, lineStyle: x.style == null ? 2 : x.style, axisLabelVisible: i === 0, title: i === 0 ? titles : ""})); });
    });
  }
  function drawLevels(){
    if(!candle) return;
    clearLines();
    const r = D.analysis[D.sym], o = ov();
    if(!r || r.symbol !== D.sym) return;
    const P = "#B38CF2", Or = "#F59E5B", Bl = "#35BDF2", G = "#20C997", R = "#F16F7B", Y = "#F4B942";
    if(o.levels){
      if(r.prev && r.prev.day){ add(r.prev.day.high, P, "Yesterday high"); add(r.prev.day.low, P, "Yesterday low"); }
      if(r.prev && r.prev.week){ add(r.prev.week.high, P, "Last week high"); add(r.prev.week.low, P, "Last week low"); }
      const h4 = r.struct && r.struct.H4;
      if(h4){ add(h4.last_high, Or, "Recent high (4h)", 1); add(h4.last_low, Bl, "Recent low (4h)", 1); }
    }
    const p = r.plan;
    if(o.plan && p && r.decision !== "NO TRADE"){
      if(p.zone){ add(p.zone.top, Y, "Zone top"); add(p.zone.bottom, Y, "Zone bottom"); }
      add(p.entry, "#E8EEF8", "Entry", 0);
      add(p.stop, R, "Stop", 0);
      p.targets.forEach((t, i) => add(t[1], G, "TP" + (i + 1), 0));
    }
    flush();
  }

  async function load(opts){
    opts = opts || {};
    if(!D.sym || !ensure()) return;
    const my = ++token, sym = D.sym, tf = D.tf;
    if(!opts.silent){ clearLines(); data = null; live.t = null; $("chartmsg").textContent = "Loading chart..."; legend(null); }
    try{
      const j = await D.api("/api/candles/" + encodeURIComponent(sym) + "/" + tf);
      if(my !== token) return;
      data = j;
      paint(!opts.silent);
      $("chartmsg").textContent = "";
    }catch(e){ if(my === token) $("chartmsg").textContent = "Chart error: " + e.message; }
  }

  function applyLive(j){
    if(!data || live.t == null) return;
    const sh = x => x + off(), up = c => c.close >= c.open;
    j.candles.forEach(c => {
      if(c.time < live.t) return;
      if(c.time > live.t){ KS.forEach(k => { live.prev[k] = live.cur[k]; }); live.t = c.time; }
      const lc = data.candles[data.candles.length - 1];
      if(lc.time === c.time){ lc.open = c.open; lc.high = c.high; lc.low = c.low; lc.close = c.close; }
      else data.candles.push({time: c.time, open: c.open, high: c.high, low: c.low, close: c.close});
      candle.update({time: sh(c.time), open: c.open, high: c.high, low: c.low, close: c.close});
      if(ov().volume && c.volume != null) vol.update({time: sh(c.time), value: c.volume, color: up(c) ? "rgba(32,201,151,.45)" : "rgba(241,111,123,.45)"});
      if(ov().ema) KS.forEach(k => { const al = 2 / (k + 1), v = al * c.close + (1 - al) * live.prev[k]; live.cur[k] = v; ema[k].update({time: sh(c.time), value: v}); });
    });
    legend(null);
  }
  async function pollLive(){
    if(liveBusy || !data || !candle) return;
    liveBusy = true;
    const sym = D.sym, tf = D.tf;
    try{
      const j = await D.api("/api/live/" + encodeURIComponent(sym) + "/" + tf);
      if(j.busy || sym !== D.sym || tf !== D.tf) return;
      applyLive(j);
    }catch(e){}
    finally{ liveBusy = false; }
  }

  buildBar();
  D.on("symbol", () => load());
  D.on("tf", () => load());
  D.on("analysis", drawLevels);
  setInterval(pollLive, 1000);
  setInterval(() => { if(data) load({silent: true}); }, 60000);
})();
// END OF FILE
