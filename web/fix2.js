(function(){
  const $ = id => document.getElementById(id);
  const css = document.createElement("style");
  css.textContent = `
.kbdeck .chartrow{min-height:110px}
.kbdeck #chartbox{min-height:110px}
.kbdeck .tabpanel{min-height:120px}
@media (max-width:1350px){.kbdeck #deck{grid-template-columns:250px minmax(0,1fr) 340px}}
@media (max-height:820px){
 header{padding:2px 14px!important;min-height:0}
 header h1{font-size:13px!important}
 header h1 small{display:none}
 .clocks{gap:14px!important}
 .clock{display:flex;gap:6px;align-items:baseline}
 .clock b{font-size:14px!important}
 .clock span{font-size:10px!important}
 #livebar{padding:2px 14px!important;column-gap:16px}
 #livebar .lbrow{margin:1px 0!important;gap:6px!important}
 #lbprice b{font-size:15px!important}
 #symfilter{width:120px;padding:3px 6px}
 #symsel{min-width:210px;font-size:13px;padding:3px 6px}
 #livebar button{padding:3px 10px;font-size:13px}
 .kbdeck #deck{padding:6px;gap:6px}
 .kbdeck .dcol{gap:6px}
 .kbdeck .dcol>.panel{padding:8px 10px}
 .kbdeck .panel h2{margin:0 0 4px;font-size:10px}
 #chartpanel>h2{display:none}
 #tfbtns{margin:2px 0 6px}
 .dialrow svg{width:136px;height:136px}
 .lg{margin:2px 0;font-size:11px}
 .lg b{font-size:12px}
 #radarbar{padding:4px 12px!important;min-height:0!important}
 #easybar{padding:4px 14px!important}
 .eb-do,.eb-note{display:none!important}
 #wl td:first-child .mut{display:none}
 #wl td{padding:4px 3px!important}
}
`;
  document.head.appendChild(css);

  const mq = window.matchMedia("(max-height:820px)");
  function clocks(){
    if(!mq.matches) return;
    document.querySelectorAll("#clocks .clock span").forEach(sp => {
      const t = sp.textContent;
      if(t.indexOf("\u00b7") >= 0) sp.textContent = t.split("\u00b7")[0].trim();
    });
  }
  function zone(){
    const z = document.querySelector(".zonebox");
    if(!z) return;
    const a = (window.KB || {}).lastA;
    z.style.display = (a && a.plan && a.decision !== "NO TRADE") ? "flex" : "none";
  }
  setInterval(() => { try{ clocks(); }catch(e){} try{ zone(); }catch(e){} }, 250);
})();
