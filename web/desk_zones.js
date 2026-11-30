(function(){
  "use strict";
  const D = window.DESK, $ = D.$;
  const NOTE = "FVG = unfilled gap. OB = order-block CANDIDATE (not confirmed). EQH/EQL = equal highs/lows (liquidity); grey = already swept.";
  let cv = null, ctx = null, zones = null, zkey = "", fetching = false, lastFetch = 0, raf = 0, subscribed = false;
  const flags = () => Object.assign({liq: false, fvg: false, ob: false}, D.store.get("overlays", {}));
  const need = () => { const f = flags(); return !!(f.liq || f.fvg || f.ob); };
  const schedule = () => { if(!raf) raf = requestAnimationFrame(draw); };

  function ensureCanvas(){
    if(cv) return true;
    const bx = $("cbox");
    if(!bx) return false;
    cv = document.createElement("canvas");
    cv.style.cssText = "position:absolute;left:0;top:0;pointer-events:none;z-index:3";
    bx.appendChild(cv);
    ctx = cv.getContext("2d");
    return true;
  }
  function plotWidth(api, w){
    try{ const pw = api.main.priceScale("right").width(); if(pw > 0) return Math.max(0, w - pw); }catch(e){}
    return Math.max(0, w - 64);
  }
  function plotHeight(api, h){
    try{ const th = api.main.timeScale().height(); if(th > 0) return Math.max(20, h - th); }catch(e){}
    return Math.max(20, h - 26);
  }
  function rect(x1, y1, x2, y2, fill, stroke, dash, label, lcol){
    const x = Math.min(x1, x2), y = Math.min(y1, y2), w = Math.abs(x2 - x1), h = Math.max(2, Math.abs(y2 - y1));
    ctx.fillStyle = fill; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = stroke; ctx.lineWidth = 1; ctx.setLineDash(dash || []); ctx.strokeRect(x + 0.5, y + 0.5, Math.max(1, w - 1), h - 1); ctx.setLineDash([]);
    if(label && h >= 12 && w > 40){ ctx.fillStyle = lcol; ctx.font = "10px Segoe UI, sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "top"; ctx.fillText(label, x + 4, y + 2); }
  }
  function draw(){
    raf = 0;
    if(!ensureCanvas()) return;
    const bx = $("cbox"), w = bx.clientWidth, h = bx.clientHeight, dpr = window.devicePixelRatio || 1;
    if(cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)){
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.width = w + "px"; cv.style.height = h + "px";
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const api = D.chartApi;
    if(!api || !zones || !need() || zones.symbol !== D.sym || zones.tf !== D.tf) return;
    const f = flags(), cs = api.candle, ts = api.main.timeScale(), off = api.off(), pw = plotWidth(api, w), ph = plotHeight(api, h);
    ctx.save(); ctx.beginPath(); ctx.rect(0, 0, pw + 1, ph); ctx.clip();
    const Y = p => cs.priceToCoordinate(p);
    const X = t => { const x = ts.timeToCoordinate(t + off); return x == null ? 0 : Math.max(0, x); };
    if(f.fvg) (zones.fvg || []).forEach(g => {
      const y1 = Y(g.top), y2 = Y(g.bottom);
      if(y1 == null || y2 == null) return;
      const bull = g.type === "Bullish";
      rect(X(g.time), y1, pw, y2, bull ? "rgba(32,201,151,.13)" : "rgba(241,111,123,.13)", bull ? "rgba(32,201,151,.55)" : "rgba(241,111,123,.55)", null, bull ? "FVG bullish" : "FVG bearish", bull ? "#20C997" : "#F16F7B");
    });
    if(f.ob) (zones.ob || []).forEach(g => {
      const y1 = Y(g.top), y2 = Y(g.bottom);
      if(y1 == null || y2 == null) return;
      rect(X(g.time), y1, pw, y2, "rgba(53,189,242,.12)", "rgba(53,189,242,.75)", [4, 3], "OB candidate " + (g.type === "Bullish" ? "(bull)" : "(bear)"), "#35BDF2");
    });
    if(f.liq){
      const lines = (arr, tag) => (arr || []).forEach(e => {
        const y = Y(e.level);
        if(y == null || y < 0 || y > h) return;
        ctx.strokeStyle = e.swept ? "rgba(147,164,189,.55)" : "rgba(179,140,242,.9)";
        ctx.setLineDash([6, 4]); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(pw, y + 0.5); ctx.stroke(); ctx.setLineDash([]);
        ctx.fillStyle = e.swept ? "#93A4BD" : "#B38CF2"; ctx.font = "10px Segoe UI, sans-serif"; ctx.textAlign = "right"; ctx.textBaseline = "bottom";
        ctx.fillText(tag + " x" + e.touches + (e.swept ? " swept" : ""), pw - 4, y - 1); ctx.textAlign = "left";
      });
      lines(zones.liquidity && zones.liquidity.high, "EQH");
      lines(zones.liquidity && zones.liquidity.low, "EQL");
    }
    ctx.restore();
  }

  function showNote(){
    const m = $("chartmsg");
    if(!m) return;
    if(need() && m.textContent === "") m.textContent = NOTE;
    else if(!need() && m.textContent === NOTE) m.textContent = "";
  }
  async function refresh(force){
    showNote();
    if(!need() || !D.sym){ schedule(); return; }
    const k = D.sym + "|" + D.tf;
    if(fetching || (!force && zones && zkey === k && Date.now() - lastFetch < 60000)){ schedule(); return; }
    fetching = true;
    const sym = D.sym, tf = D.tf;
    try{
      const j = await D.api("/api/zones/" + encodeURIComponent(sym) + "/" + tf);
      if(sym === D.sym && tf === D.tf){ zones = j; zkey = k; lastFetch = Date.now(); }
    }catch(e){ if(sym === D.sym && tf === D.tf){ zones = null; zkey = ""; } }
    finally{ fetching = false; showNote(); schedule(); }
  }

  D.on("chart-ready", () => { if(!subscribed && D.chartApi){ subscribed = true; D.chartApi.main.timeScale().subscribeVisibleLogicalRangeChange(schedule); } });
  D.on("chart-paint", () => refresh(false));
  D.on("symbol", () => { zones = null; zkey = ""; schedule(); });
  D.on("tf", () => { zones = null; zkey = ""; schedule(); });
  setInterval(schedule, 500);
  setInterval(() => { if(need()) refresh(true); }, 60000);
})();
// END OF FILE
