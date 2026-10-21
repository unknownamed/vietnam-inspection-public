/* Saved-current Rn only. A report response may precede the original DOM render. */
(() => {
  'use strict';
  if(window.__TeamSummaryReportV5)return;window.__TeamSummaryReportV5=true;
  const panel=document.getElementById('reportPanel'),photo=document.querySelector('main[data-photo]')?.dataset.photo;
  if(!panel||!photo)return;
  const box=document.createElement('div');box.id='operatorReportSummaryV1';box.hidden=true;
  panel.insertBefore(box,document.getElementById('reportRows')?.closest('table')||panel.firstChild);
  const style=document.createElement('style');style.textContent='body.summary-historical-v1 #operatorSummaryV1{display:none!important}@media print{#operatorSummaryV1{display:none!important}#operatorReportSummaryV1 h2{font-size:11pt}#operatorReportSummaryV1 h3{font-size:10pt}#operatorReportSummaryV1 p,#operatorReportSummaryV1 li{font-size:9pt;line-height:1.25;margin:1mm 0}}';document.head.append(style);
  let epoch=0,reportEpoch=0,bundleEpoch=0,bundleRead=0,pendingBundleWrites=0,binding=null,currentBundle=null,historicalReport=false;
  let attempted=null,inFlight=false,scheduled=false,published=null,publishedHTML='';
  const printClass='Team-report-summary-print-once-v1';
  const printStyle=document.createElement('style');
  printStyle.textContent='@media print{body.'+printClass+' #operatorR01SavedV1{display:none!important}}';
  document.head.append(printStyle);
  function historyGuard(){
    const selected=document.getElementById('bundleVersions')?.value;
    document.body.classList.toggle('summary-historical-v1',historicalReport||currentBundle===null||
      (selected&&selected!==String(currentBundle)));
  }
  historyGuard();
  function clear(){++epoch;published=null;publishedHTML='';document.body.classList.remove(printClass);box.hidden=true;box.replaceChildren();}
  function sameView(b){
    const text=document.getElementById('reportScope')?.textContent||'';
    const versions=document.getElementById('reportVersions');
    return currentBundle===b.bundle&&document.getElementById('bundleVersions')?.value===String(b.bundle)&&
      document.getElementById('history')?.value===b.mapping&&!panel.hidden&&text.includes('ROI v'+b.bundle+' · R'+b.revision+' ·')&&
      (!versions||versions.value===String(b.revision)||(b.revision===0&&versions.options.length===0&&versions.value===''))&&document.getElementById('lang')?.value===b.lang;
  }
  // Printing removes only a proven duplicate. The standalone saved fragment is
  // the fallback whenever this exact rendered summary cannot be demonstrated.
  window.addEventListener('beforeprint',()=>{
    const rendered=published===binding&&published&&sameView(published)&&
      document.querySelector('main[data-photo]')?.dataset.photo===photo&&
      box.isConnected&&!box.hidden&&!box.closest('[hidden]')&&box.innerHTML===publishedHTML&&
      box.textContent.trim()&&box.getClientRects().length>0&&document.getElementById('print')?.disabled===false;
    const css=rendered?window.getComputedStyle(box):null;
    document.body.classList.toggle(printClass,!!rendered&&css.display!=='none'&&
      css.visibility!=='hidden'&&css.visibility!=='collapse'&&css.opacity!=='0');
  });
  window.addEventListener('afterprint',()=>document.body.classList.remove(printClass));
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
      box.innerHTML=html;box.hidden=!html;published=html.trim()?b:null;publishedHTML=box.innerHTML;
    }catch(_){/* no stale summary and no same-binding retry */}
    finally{inFlight=false;schedule();}
  }
  const previous=window.fetch;
  window.fetch=async function(...args){
    const input=args[0],options=args[1]||{};
    const url=new URL(typeof input==='string'||input instanceof URL?input:input.url,location.href);
    const method=String(options.method||input?.method||'GET').toUpperCase();
    const match=url.origin===location.origin&&url.pathname.match(/^\/api\/operator-multi-roi\/([a-f0-9-]{36})\/(?:report|r01-report)\/([a-f0-9-]{36})$/);
    const mine=match&&match[1]===photo,base='/api/operator-multi-roi/'+photo;let own;
    const stateMine=url.origin===location.origin&&((url.pathname===base&&['GET','PUT'].includes(method))||(method==='POST'&&[base+'/confirm',base+'/map'].includes(url.pathname)));
    const mutation=stateMine&&method!=='GET',stateOwn=mutation?++bundleEpoch:bundleEpoch,stateRead=stateMine?++bundleRead:0,readAllowed=pendingBundleWrites===0;
    if(mutation){pendingBundleWrites++;++reportEpoch;binding=null;attempted=null;historicalReport=true;clear();historyGuard();}
    if(mine){clear();binding=null;attempted=null;own=++reportEpoch;}
    let response;
    try{response=await previous.apply(this,args);}finally{if(mutation)pendingBundleWrites--;}
    if(stateMine&&response.ok){
      try{
        const v=await response.clone().json(),n=v.bundle?.revision;
        const ordered=stateOwn===bundleEpoch&&(mutation||(readAllowed&&pendingBundleWrites===0&&stateRead===bundleRead));
        const valid=v.context?.photo_id===photo&&/^[a-f0-9]{64}$/.test(v.context_sha256||'')&&
          (v.bundle===null||(Number.isSafeInteger(n)&&n>=1&&v.bundle.photo_id===photo&&v.bundle.context?.photo_id===photo));
        if(ordered&&valid&&(currentBundle===null||Number.isSafeInteger(n)&&n>=currentBundle)){
          currentBundle=v.bundle?n:null;
          historicalReport=!(v.confirmation_current===true&&v.current_mapping?.photo_id===photo&&v.current_mapping.bundle_revision===n);
          queueMicrotask(()=>{historyGuard();schedule();});
        }
      }catch(_){}
    }
    if(mine&&response.ok&&(method==='GET'||method==='PUT')){
      try{
        const v=await response.clone().json();
        if(own===reportEpoch&&v.mapping?.photo_id===photo&&v.mapping.mapping_id===match[2]&&v.operator_report){
          const rn=v.operator_report.revision,history=v.operator_report_history,latest=v.latest_report_revision??history?.[0];
          const isLatest=Array.isArray(history)&&Number.isSafeInteger(rn)&&rn>=0&&(rn===0?history.length===0&&(latest===0||latest===undefined):rn===latest&&history[0]===rn);
          historicalReport=v.current!==true||!isLatest;historyGuard();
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
