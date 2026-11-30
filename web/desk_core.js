(function(){
  "use strict";
  const D = window.DESK = {sym: "", tf: "M15", cat: "All", ticks: {}, rows: [], events: [], analysis: {}, news: {}, status: null, sess: null,
    symbols: [], wl: [], handlers: {}, analyzing: {}, connected: true, busy: false, lastResp: 0, radarNow: 0, tab: "technical"};
  const $ = D.$ = id => document.getElementById(id);
  D.esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  D.on = (e, fn) => { (D.handlers[e] = D.handlers[e] || []).push(fn); };
  D.emit = (e, x) => { (D.handlers[e] || []).forEach(fn => { try{ fn(x); }catch(err){ console.error("desk handler", e, err); } }); };
  D.num = (v, d) => (v == null || isNaN(v)) ? "-" : Number(v).toFixed(d == null ? 2 : d);
  D.setHtml = (el, h) => { if(el && el._h !== h){ el.innerHTML = h; el._h = h; } };
  const mem = {};
  D.store = {
    get: (k, def) => { try{ const v = localStorage.getItem("kbd_" + k); return v == null ? (k in mem ? mem[k] : def) : JSON.parse(v); }catch(e){ return k in mem ? mem[k] : def; } },
    set: (k, v) => { mem[k] = v; try{ localStorage.setItem("kbd_" + k, JSON.stringify(v)); }catch(e){} }
  };
  D.auto = () => D.store.get("auto", true) !== false;
  D.tf = D.store.get("tf", "M15");
  D.cat = D.store.get("cat", "All");
  D.tab = D.store.get("tab", "technical");

  D.api = async function(path){
    const r = await fetch(path);
    let j = null;
    try{ j = await r.json(); }catch(e){}
    if(!r.ok) throw new Error((j && j.error) || ("HTTP " + r.status));
    return j;
  };
  D.post = async function(path, body){
    const r = await fetch(path, {method: "POST", headers: {"X-Khanbaba": "1", "Content-Type": "application/json"}, body: JSON.stringify(body || {})});
    let j = null;
    try{ j = await r.json(); }catch(e){}
    if(!r.ok) throw new Error((j && j.error) || ("HTTP " + r.status));
    return j;
  };
  D.catOf = n => { const r = D.rows.find(x => x.symbol === n); return r ? r.category : "custom"; };

  let tBusy = false, rBusy = false;
  async function pollTicks(){
    if(tBusy) return;
    tBusy = true;
    try{
      const names = D.wl.slice();
      if(D.sym && names.indexOf(D.sym) < 0) names.push(D.sym);
      if(!names.length) return;
      const j = await D.api("/api/ticks?symbols=" + encodeURIComponent(names.join(",")));
      D.lastResp = Date.now();
      if(j.busy){ D.busy = true; return; }
      D.busy = false;
      D.connected = j.connected !== false;
      Object.assign(D.ticks, j.ticks || {});
      D.emit("ticks", D.ticks);
    }catch(e){ D.emit("net-error", e); }
    finally{ tBusy = false; }
  }
  async function pollRadar(){
    if(rBusy) return;
    rBusy = true;
    try{
      const j = await D.api("/api/radar?focus=" + encodeURIComponent(D.sym || "") + "&since=1e12");
      D.rows = j.rows || [];
      D.events = j.events || [];
      D.wl = D.rows.filter(r => r.category !== "other").map(r => r.symbol);
      D.radarNow = j.now;
      D.lastResp = Date.now();
      D.emit("rows", D.rows);
    }catch(e){}
    finally{ rBusy = false; }
  }
  async function pollNews(){
    const s = D.sym;
    if(!s) return;
    try{ const j = await D.api("/api/news?symbol=" + encodeURIComponent(s)); D.news[s] = j; if(s === D.sym) D.emit("news", j); }catch(e){}
  }
  async function pollStatus(){ try{ D.status = await D.api("/api/status"); D.emit("status", D.status); }catch(e){} }
  async function pollSess(){ try{ D.sess = await D.api("/api/sessions"); D.emit("sess", D.sess); }catch(e){} }

  D.loadSymbols = async function(){
    try{ const j = await D.api("/api/symbols"); D.symbols = j.symbols || []; }catch(e){ D.symbols = []; }
  };

  D.loadAnalysis = async function(sym, force){
    if(!sym || D.analyzing[sym]) return;
    D.analyzing[sym] = true;
    D.emit("analysis-start", sym);
    try{
      let r = null;
      if(!force){
        try{
          const j = await D.api("/api/radar?focus=" + encodeURIComponent(sym) + "&since=0");
          const row = (j.rows || []).find(x => x.symbol === sym);
          const ageS = row && row.analyzed ? j.now - row.analyzed : null;
          if(j.focus && ageS != null && ageS < 300) r = j.focus;
        }catch(e){}
      }
      if(!r) r = await D.api("/api/analyze/" + encodeURIComponent(sym));
      D.analysis[sym] = r;
      if(sym === D.sym) D.emit("analysis", r);
    }catch(e){
      if(sym === D.sym) D.emit("analysis-error", {sym: sym, error: e.message});
    }finally{
      D.analyzing[sym] = false;
      if(sym === D.sym) D.emit("analysis-end", sym);
    }
  };

  D.select = function(sym){
    sym = String(sym || "").toUpperCase().trim();
    if(!sym || sym === D.sym) return;
    D.sym = sym;
    D.store.set("sym", sym);
    D.emit("symbol", sym);
    pollNews();
    if(D.auto()) D.loadAnalysis(sym, false);
  };
  D.setTf = function(tf){ if(tf === D.tf) return; D.tf = tf; D.store.set("tf", tf); D.emit("tf", tf); };
  D.addWatch = async function(sym){ await D.post("/api/watchlist/add", {name: sym, category: "auto"}); await pollRadar(); };
  D.removeWatch = async function(sym){ await D.post("/api/watchlist/remove", {name: sym}); await pollRadar(); };

  D.boot = async function(){
    await Promise.all([D.loadSymbols(), pollRadar()]);
    D.emit("boot");
    const saved = D.store.get("sym", "");
    const ok = saved && (D.wl.indexOf(saved) >= 0 || D.symbols.some(s => s.name === saved));
    D.select(ok ? saved : (D.wl.indexOf("XAUUSD") >= 0 ? "XAUUSD" : (D.wl[0] || "EURUSD")));
    setInterval(pollTicks, 1000);
    setInterval(pollRadar, 3000);
    setInterval(pollNews, 20000);
    setInterval(pollStatus, 10000);
    setInterval(pollSess, 60000);
    setInterval(() => { if(D.auto() && D.sym) D.loadAnalysis(D.sym, false); }, 90000);
    pollTicks(); pollStatus(); pollSess();
  };
})();
// END OF FILE
