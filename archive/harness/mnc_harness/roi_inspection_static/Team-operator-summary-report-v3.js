/* Saved-current Rn only. A report response may precede the original DOM render. */
(() => {
  'use strict';
  if(window.__TeamSummaryReportV3)return;window.__TeamSummaryReportV3=true;
  const panel=document.getElementById('reportPanel'),photo=document.querySelector('main[data-photo]')?.dataset.photo;
  if(!panel||!photo)return;
  const box=document.createElement('div');box.id='operatorReportSummaryV1';box.hidden=true;
  panel.insertBefore(box,document.getElementById('reportRows')?.closest('table')||panel.firstChild);
  const style=document.createElement('style');style.textContent='body.summary-historical-v1 #operatorSummaryV1{display:none!important}@media print{#operatorSummaryV1{display:none!important}#operatorReportSummaryV1 h2{font-size:11pt}#operatorReportSummaryV1 h3{font-size:10pt}#operatorReportSummaryV1 p,#operatorReportSummaryV1 li{font-size:9pt;line-height:1.25;margin:1mm 0}}';document.head.append(style);
  let epoch=0,reportEpoch=0,binding=null,currentBundle=null,historicalReport=false;
  let attempted=null,inFlight=false,scheduled=false;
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
    return currentBundle===b.bundle&&document.getElementById('bundleVersions')?.value===String(b.bundle)&&
      document.getElementById('history')?.value===b.mapping&&!panel.hidden&&text.includes('ROI v'+b.bundle+' · R'+b.revision+' ·')&&
      (!versions||versions.value===String(b.revision))&&document.getElementById('lang')?.value===b.lang;
  }
  // DOM changes only re-evaluate readiness. Each response/language binding gets
  // one GET, with one flight total; an error never creates a retry or model call.
  function schedule(){
    if(scheduled)return;scheduled=true;
    queueMicrotask(()=>{
      scheduled=false;const b=binding;
      if(!b?.current||inFlight||attempted===b||!sameView(b))return;
      attempted=b;show(b);
    });
  }
  async function show(b){
    clear();const own=epoch;inFlight=true;
    try{
      const q=new URLSearchParams({report_revision:b.revision,lang:b.lang});
      const r=await fetch('/api/operator-summary-report/'+photo+'/'+b.mapping+'?'+q,{cache:'no-store'});
      const html=r.ok?await r.text():'';
      if(own!==epoch||binding!==b||!sameView(b))return;
      box.innerHTML=html;box.hidden=!html;
    }catch(_){/* no stale summary and no same-binding retry */}
    finally{inFlight=false;schedule();}
  }
  const previous=window.fetch;
  window.fetch=async function(...args){
    const input=args[0],options=args[1]||{};
    const url=new URL(typeof input==='string'||input instanceof URL?input:input.url,location.href);
    const method=String(options.method||input?.method||'GET').toUpperCase();
    const match=url.origin===location.origin&&url.pathname.match(/^\/api\/operator-multi-roi\/([a-f0-9-]{36})\/report\/([a-f0-9-]{36})$/);
    const mine=match&&match[1]===photo;let own;
    if(mine){clear();binding=null;attempted=null;own=++reportEpoch;}
    const response=await previous.apply(this,args);
    if(response.ok&&url.origin===location.origin&&url.pathname==='/api/operator-multi-roi/'+photo){
      try{const v=await response.clone().json();if(v.bundle){currentBundle=v.bundle.revision;queueMicrotask(()=>{historyGuard();schedule();});}}catch(_){}
    }
    if(mine&&response.ok&&(method==='GET'||method==='PUT')){
      try{
        const v=await response.clone().json();
        if(own===reportEpoch&&v.mapping?.mapping_id===match[2]&&v.operator_report){
          historicalReport=v.current!==true;historyGuard();
          binding={mapping:match[2],bundle:v.mapping.bundle_revision,revision:v.operator_report.revision,
                   current:v.current===true,lang:document.getElementById('lang')?.value||'ko'};
          schedule();
        }
      }catch(_){/* original response/error handling unchanged */}
    }
    return response;
  };
  const observer=new MutationObserver(rows=>{
    if(!rows.some(r=>r.target!==box&&!box.contains(r.target))||!binding)return;
    // A stale or hidden view invalidates an in-flight publication. Once the
    // original saved Rn is actually rendered, readiness can admit its first GET.
    if(!sameView(binding)){clear();return;}
    schedule();
  });observer.observe(panel,{subtree:true,childList:true,attributes:true,attributeFilter:['hidden']});
  document.getElementById('lang')?.addEventListener('change',()=>{
    clear();
    if(binding){binding={...binding,lang:document.getElementById('lang').value};attempted=null;schedule();}
  });
  for(const id of ['regions','overlay','x','y','w','h','regionName','bundleVersions','history']){
    const node=document.getElementById(id);const edited=()=>{++reportEpoch;binding=null;attempted=null;clear();};
    node?.addEventListener('input',edited);node?.addEventListener('change',edited);
    if(id==='overlay')node?.addEventListener('pointerdown',edited);
    if(id==='bundleVersions')node?.addEventListener('change',()=>{historicalReport=false;historyGuard();});
  }
  fetch('/api/operator-multi-roi/'+photo,{cache:'no-store'}).catch(()=>{});
})();
