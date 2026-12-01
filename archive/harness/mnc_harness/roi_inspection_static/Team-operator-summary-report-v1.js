/* Current saved report only. GET-only derived summary, never edits Rn/notes. */
(() => {
  'use strict';
  if(window.__TeamSummaryReportV1)return;window.__TeamSummaryReportV1=true;
  const panel=document.getElementById('reportPanel'),photo=document.querySelector('main[data-photo]')?.dataset.photo;
  if(!panel||!photo)return;
  const box=document.createElement('div');box.id='operatorReportSummaryV1';box.hidden=true;
  panel.insertBefore(box,document.getElementById('reportRows')?.closest('table')||panel.firstChild);
  const style=document.createElement('style');style.textContent='body.summary-historical-v1 #operatorSummaryV1{display:none!important}@media print{#operatorSummaryV1{display:none!important}#operatorReportSummaryV1 h2{font-size:11pt}#operatorReportSummaryV1 h3{font-size:10pt}#operatorReportSummaryV1 p,#operatorReportSummaryV1 li{font-size:9pt;line-height:1.25;margin:1mm 0}}';document.head.append(style);
  let epoch=0,binding=null,currentBundle=null,historicalReport=false;
  function historyGuard(){
    const selected=document.getElementById('bundleVersions')?.value;
    document.body.classList.toggle('summary-historical-v1',historicalReport||currentBundle===null||
      (selected&&selected!==String(currentBundle)));
  }
  historyGuard();
  function clear(){++epoch;box.hidden=true;box.replaceChildren();}
  function sameView(b){
    const text=document.getElementById('reportScope')?.textContent||'';
    const versions=document.getElementById('reportVersions');
    return !panel.hidden&&text.includes('ROI v'+b.bundle+' · R'+b.revision+' ·')&&
      (!versions||versions.value===String(b.revision))&&document.getElementById('lang')?.value===b.lang;
  }
  async function show(b){
    clear();const own=epoch;
    if(!b.current||!sameView(b))return;
    try{
      const q=new URLSearchParams({report_revision:b.revision,lang:b.lang});
      const r=await fetch('/api/operator-summary-report/'+photo+'/'+b.mapping+'?'+q,{cache:'no-store'});
      const html=r.ok?await r.text():'';
      if(own!==epoch||binding!==b||!sameView(b))return;
      box.innerHTML=html;box.hidden=!html;
    }catch(_){/* no stale current summary, no retries */}
  }
  const previous=window.fetch;
  window.fetch=async function(...args){
    const input=args[0],options=args[1]||{};
    const url=new URL(typeof input==='string'||input instanceof URL?input:input.url,location.href);
    const method=String(options.method||input?.method||'GET').toUpperCase();
    const match=url.origin===location.origin&&url.pathname.match(/^\/api\/operator-multi-roi\/([a-f0-9-]{36})\/report\/([a-f0-9-]{36})$/);
    const mine=match&&match[1]===photo;let own;
    if(mine){clear();binding=null;own=epoch;}
    const response=await previous.apply(this,args);
    if(response.ok&&url.origin===location.origin&&url.pathname==='/api/operator-multi-roi/'+photo){
      try{const v=await response.clone().json();if(v.bundle){currentBundle=v.bundle.revision;setTimeout(historyGuard,0);}}catch(_){}
    }
    if(mine&&response.ok&&(method==='GET'||method==='PUT')){
      try{
        const v=await response.clone().json();
        if(own===epoch&&v.mapping?.mapping_id===match[2]&&v.operator_report){
          historicalReport=v.current!==true;historyGuard();
          binding={mapping:match[2],bundle:v.mapping.bundle_revision,revision:v.operator_report.revision,
                   current:v.current===true,lang:document.getElementById('lang')?.value||'ko'};
          const b=binding;setTimeout(()=>{if(binding===b)show(b);},0);
        }
      }catch(_){/* original response/error handling unchanged */}
    }
    return response;
  };
  const observer=new MutationObserver(rows=>{
    if(rows.some(r=>r.target!==box&&!box.contains(r.target))&&binding){
      if(!sameView(binding)){clear();return;}
      // Existing language render uses the same saved mapping and Rn.
    }
  });observer.observe(panel,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden']});
  document.getElementById('lang')?.addEventListener('change',()=>{
    if(binding){binding={...binding,lang:document.getElementById('lang').value};const b=binding;setTimeout(()=>show(b),0);}else clear();
  });
  // ROI edits and switching photo/history cannot leave a current report summary visible.
  for(const id of ['regions','overlay','x','y','w','h','regionName','bundleVersions','history']){
    const node=document.getElementById(id);node?.addEventListener('input',clear);node?.addEventListener('change',clear);
    if(id==='overlay')node?.addEventListener('pointerdown',clear);
    if(id==='bundleVersions')node?.addEventListener('change',()=>{historicalReport=false;historyGuard();});
  }
  // This single read obtains current revision only; it cannot start a model call.
  fetch('/api/operator-multi-roi/'+photo,{cache:'no-store'}).catch(()=>{});
})();
