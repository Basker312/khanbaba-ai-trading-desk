(function(){
  const $ = id => document.getElementById(id);
  const css = document.createElement("style");
  css.textContent = `
html{color-scheme:dark}
*{scrollbar-color:#2a3d5f #0a1322;scrollbar-width:thin}
header{padding:6px 16px!important}
.clock b{font-size:16px!important}
.clock span{font-size:10px!important}
#livebar{display:flex!important;flex-wrap:wrap;align-items:center;column-gap:24px;padding:6px 16px!important}
#livebar .lbrow{margin:2px 0}
#lbprice b{font-size:18px}
.kbdeck #deck{grid-template-columns:300px minmax(0,1fr) 380px}
.kbdeck .dcol>.fill{overflow-x:hidden}
#wl td{padding:5px 3px}
#chartbox{position:relative}
#chartbox>.tv-lightweight-charts{position:absolute!important;left:0;top:0}
.kbdeck #chartpanel{flex:none}
.kbdeck .tabpanel{flex:1 1 0;min-height:160px}
#splitter{flex:none;height:10px;margin:-9px 0;cursor:row-resize;position:relative;z-index:5}
#splitter::after{content:"";position:absolute;left:40%;right:40%;top:3px;height:4px;border-radius:3px;background:#1b2a45}
#splitter:hover::after,#splitter.drag::after{background:var(--blue)}
`;
  document.head.appendChild(css);

  // ---------- draggable divider between the chart and the tabs ----------
  const cp = $("chartpanel"), tp = document.querySelector(".tabpanel");
  if(cp && tp && cp.parentNode === tp.parentNode){
    const col = cp.parentNode;
    const sp = document.createElement("div");
    sp.id = "splitter";
    sp.title = "Drag up or down to resize the chart. Double-click to reset.";
    col.insertBefore(sp, tp);
    const KEY = "kb_chart_h";
    const clamp = h => Math.max(150, Math.min(h, col.clientHeight - 150));
    const setH = h => { cp.style.flex = "none"; cp.style.height = clamp(h) + "px"; };
    let saved = null;
    try{ saved = parseFloat(localStorage.getItem(KEY)); }catch(e){}
    setH(saved && saved > 0 ? saved : col.clientHeight * 0.6);
    let y0 = 0, h0 = 0;
    sp.addEventListener("pointerdown", e => { y0 = e.clientY; h0 = cp.offsetHeight; sp.setPointerCapture(e.pointerId); sp.classList.add("drag"); e.preventDefault(); });
    sp.addEventListener("pointermove", e => { if(sp.classList.contains("drag")) setH(h0 + e.clientY - y0); });
    const end = () => {
      if(!sp.classList.contains("drag")) return;
      sp.classList.remove("drag");
      try{ localStorage.setItem(KEY, String(cp.offsetHeight)); }catch(e){}
    };
    sp.addEventListener("pointerup", end);
    sp.addEventListener("pointercancel", end);
    sp.addEventListener("dblclick", () => { setH(col.clientHeight * 0.6); try{ localStorage.removeItem(KEY); }catch(e){} });
    window.addEventListener("resize", () => setH(cp.offsetHeight));
  }

  // ---------- keep the chart exactly the size of its box ----------
  let lw = 0, lh = 0;
  function fit(){
    const b = $("chartbox");
    if(!b || !window.KBChart || !window.KBChart.fit) return;
    const w = b.clientWidth, h = b.clientHeight;
    if(w !== lw || h !== lh){ lw = w; lh = h; window.KBChart.fit(); }
  }
  setInterval(fit, 400);
  setTimeout(() => { lw = 0; fit(); }, 800);
  setTimeout(() => { lw = 0; fit(); }, 2500);
})();
