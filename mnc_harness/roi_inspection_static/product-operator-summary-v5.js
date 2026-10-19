/* Optional GET-only summary. Status text is never an inference/refresh signal. */
(() => {
  'use strict';
  if (window.__operatorSummaryV5) return;
  window.__operatorSummaryV5 = true;
  const multi = document.querySelector('main[data-photo]');
  const host = multi || document.querySelector('#result') || document.querySelector('#chDecision')?.parentElement;
  if (!host) return;
  const box = document.createElement('div'); box.id = 'operatorSummaryV1'; box.hidden = true;
  box.style.cssText = 'background:#fff;border:1px solid #d6e0e8;border-radius:8px;padding:12px;margin:12px 0;line-height:1.65;overflow-wrap:anywhere';
  (multi?.querySelector(':scope > header') || null)?.after(box) || (box.isConnected || host.prepend(box));
  let dirty = false, stateKey = '', currentBundle = null, currentMap = null, expected = null;
  let stateEpoch=0,stateRead=0,stateWrites=0,reportEpoch=0,reportLocked=false,reportUnknown=false,latestRn=null;
  let epoch = 0, desired = null, inFlight = false, pending = false, timer = null;
  const $ = id => document.getElementById(id);
  function binding() {
    const lang = $('lang')?.value === 'vi' ? 'vi' : 'ko';
    if (multi) {
      const bundle = $('bundleVersions')?.value || '', map = $('history')?.value || '';
      const historical = (bundle && currentBundle !== null && bundle !== String(currentBundle)) ||
        (map && currentMap !== null && map !== currentMap);
      return {photo:multi.dataset.photo,lang,stateKey,bundle,map,dirty,historical:!!historical,expected,reportLocked,latestRn};
    }
    const a = host.querySelector('a[href*="/report"],#chReport');
    if (!a || a.hidden || a.closest('[hidden]') || !a.getAttribute('href')) return null;
    const url = new URL(a.href, location.href); if (url.origin !== location.origin) return null;
    let m = url.pathname.match(/^\/api\/thread\/inspections\/([a-f0-9-]{36})\/results\/([a-f0-9-]{36})\/report$/);
    if (m) return {photo:m[1],result:m[2],lang,dirty};
    m = url.pathname.match(/^\/api\/inspections\/([a-f0-9-]{36})\/report$/);
    return m && url.searchParams.has('assessment_id') ? {photo:m[1],result:url.searchParams.get('assessment_id'),lang,dirty} : null;
  }
  function valid(b) { return b && !b.dirty && !b.historical && !b.reportLocked && (!multi || (b.expected !== null && b.expected.photo === b.photo)); }
  function key(b) { return JSON.stringify(b); }
  function changed() {
    const b = binding(), next = key(b);
    if (!box.isConnected) (multi?.querySelector(':scope > header') || null)?.after(box) || (box.isConnected || host.prepend(box));
    if (next === desired) return; // Repeated status/render noise adds zero GETs.
    desired = next; ++epoch; box.hidden = true; box.replaceChildren();
    pending = !!valid(b); clearTimeout(timer);
    if (pending && !inFlight) timer = setTimeout(pump, 100);
  }
  async function pump() {
    timer = null;
    if (inFlight || !pending) return;
    const b = binding(), requestKey = key(b);
    if (!valid(b) || requestKey !== desired) { pending = false; return; }
    pending = false; inFlight = true; const own = epoch;
    const q = new URLSearchParams({lang:b.lang}); if (b.result) q.set('result_id',b.result);
    if (multi) {
      q.set('expected_mapping_id',b.expected.mapping);
      q.set('expected_bundle_revision',b.expected.revision);
      q.set('expected_context_sha256',b.expected.context);
      if(b.latestRn!==null)q.set('expected_report_revision',b.latestRn);
    }
    try {
      const response = await window.fetch('/api/operator-summary/'+encodeURIComponent(b.photo)+'?'+q,{cache:'no-store'});
      const rn=response.headers.get('X-Team-Report-Revision');
      const marker=!multi||(rn!==null&&/^(0|[1-9][0-9]*)$/.test(rn)&&Number.isSafeInteger(Number(rn))&&(b.latestRn===null||Number(rn)===b.latestRn));
      const html = response.ok&&marker ? await response.text() : '';
      if (own === epoch && requestKey === desired && key(binding()) === requestKey && valid(binding())) {
        box.innerHTML = html; box.hidden = !html;
      }
    } catch (_) { /* Original connection handler remains intact; no retry. */ }
    finally {
      inFlight = false;
      if (pending) timer = setTimeout(pump,100); // At most one pending generation.
    }
  }
  const observer = new MutationObserver(rows => {
    if (rows.some(r => r.target !== box && !box.contains(r.target) &&
        !r.target.closest?.('#TeamNamedROILocal'))) changed();
  });
  if (multi) {
    // Never subscribe to whole-main descendants: named status renders every second.
    observer.observe(multi,{attributes:true,attributeFilter:['data-photo']});
  } else {
    observer.observe(host,{subtree:true,childList:true,attributes:true,attributeFilter:['href','hidden']});
  }
  $('lang')?.addEventListener('change',changed);
  for (const id of ['bundleVersions','history']) {
    const node = $(id); node?.addEventListener('change',changed);
    if (node) observer.observe(node,{childList:true,attributes:true,attributeFilter:['value']});
  }
  function edited() { dirty = true; changed(); }
  for (const id of ['x','y','w','h','regionName']) $(id)?.addEventListener('input',edited);
  for (const id of ['add','remove']) $(id)?.addEventListener('click',edited);
  $('overlay')?.addEventListener('pointerdown',edited);
  if (!multi) host.addEventListener('input',edited);

  const previous = window.fetch;
  window.fetch = async function(...args) {
    const request = args[0], options = args[1] || {};
    const url = new URL(typeof request === 'string' || request instanceof URL ? request : request.url,location.href);
    const method = String(options.method || request?.method || 'GET').toUpperCase();
    const photo = binding()?.photo;
    const base = '/api/operator-multi-roi/'+photo;
    const stateResponse = multi && url.origin===location.origin && ((url.pathname === base && ['GET','PUT'].includes(method)) ||
      (method === 'POST' && [base+'/confirm',base+'/map'].includes(url.pathname)));
    const reportMatch=multi&&url.origin===location.origin&&url.pathname.match(/^\/api\/operator-multi-roi\/([a-f0-9-]{36})\/(?:report|r01-report)\/([a-f0-9-]{36})$/);
    const reportResponse=reportMatch&&reportMatch[1]===photo&&['GET','PUT'].includes(method);
    const mutation=stateResponse&&method!=='GET',stateOwn=mutation?++stateEpoch:stateEpoch;
    const readOwn=stateResponse?++stateRead:0,readAllowed=stateWrites===0;
    const reportOwn=reportResponse?++reportEpoch:reportEpoch;
    if(mutation){stateWrites++;expected=null;latestRn=null;reportLocked=true;stateKey='state-write:'+stateOwn;changed();}
    // Both manual reads and writes fence a pending summary before their first await.
    // A failed/unknown write remains locked until a verified manual latest GET.
    if(reportResponse){reportUnknown=true;reportLocked=true;stateKey='report-operation:'+reportOwn;changed();}
    let response;
    try{response=await previous.apply(this,args);}finally{if(mutation)stateWrites--;}
    if(!response.ok||url.origin!==location.origin||!photo)return response;
    const threadSave = !multi && ((method === 'PUT' && url.pathname === '/api/thread/inspections/'+photo+'/roi') ||
      (method === 'POST' && url.pathname === '/api/thread/inspections/'+photo+'/confirm'));
    const completed = multi && method === 'POST' && url.pathname === '/api/Team-named-ROI-delegate-v1/'+photo+'/inspect';
    if(stateResponse||reportResponse||threadSave||completed){
      response.clone().json().then(value=>{
        if(binding()?.photo!==photo)return;
        if(stateResponse){
          if(stateOwn!==stateEpoch||(!mutation&&(!readAllowed||stateWrites!==0||readOwn!==stateRead)))return;
          const n=value.bundle?.revision;
          if(value.context?.photo_id!==photo||!/^[a-f0-9]{64}$/.test(value.context_sha256||'')||
             !(value.bundle===null||(Number.isSafeInteger(n)&&n>=1&&value.bundle.photo_id===photo&&value.bundle.context?.photo_id===photo))||
             (currentBundle!==null&&(!Number.isSafeInteger(n)||n<currentBundle)))return;
          currentBundle=value.bundle?n:null;
          currentMap=value.current_mapping?.photo_id===photo&&value.current_mapping?.bundle_revision===n?value.current_mapping.mapping_id:null;
          expected=currentMap&&value.confirmation_current===true?
            {photo,mapping:currentMap,revision:n,context:value.context_sha256}:null;
          // State changes invalidate authored fragments; only the initial qualified
          // state may admit a server-CAS latest fragment without an observed Rn.
          if(!mutation&&latestRn===null&&reportEpoch===0)reportLocked=false;
          if(mutation)reportLocked=reportUnknown; // an unresolved report operation cannot be unlocked by a state response
          stateKey=JSON.stringify([value.context_sha256,n,value.bundle?.bundle_digest,value.bundle?.confirmation?.confirmation_sha256,value.confirmation_current,currentMap]);
          if(method!=='GET')dirty=false;
          changed();
        }else if(reportResponse){
          if(reportOwn!==reportEpoch||!expected||value.mapping?.photo_id!==photo||value.mapping.mapping_id!==reportMatch[2]||
             value.mapping.mapping_id!==expected.mapping||value.mapping.bundle_revision!==expected.revision||value.current!==true)return;
          const revision=value.operator_report?.revision,history=value.operator_report_history;
          if(!Number.isSafeInteger(revision)||revision<0||!Array.isArray(history))return;
          const latest=Number.isSafeInteger(value.latest_report_revision)?value.latest_report_revision:history[0];
          const current=revision===0?history.length===0&&(latest===0||latest===undefined):revision===latest&&history[0]===revision;
          if(!current)return; // Historical Rn never refreshes the default latest summary.
          latestRn=revision;reportUnknown=false;reportLocked=false;stateKey='report-latest:'+reportOwn+':'+revision;changed();
        }else if(threadSave){dirty=false;changed();}
        else if(value.mapping_current===true&&typeof value.mapping_id==='string'){
          expected=null;stateKey=JSON.stringify(['completed',value.mapping_id]);changed();
        }
      }).catch(()=>{});
    }
    return response; // Original response/errors and the single original request are preserved.
  };
  changed();
})();
