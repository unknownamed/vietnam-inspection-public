/* Optional GET-only summary. Status text is never an inference/refresh signal. */
(() => {
  'use strict';
  if (window.__operatorSummaryV4) return;
  window.__operatorSummaryV4 = true;
  const multi = document.querySelector('main[data-photo]');
  const host = multi || document.querySelector('#result') || document.querySelector('#chDecision')?.parentElement;
  if (!host) return;
  const box = document.createElement('div'); box.id = 'operatorSummaryV1'; box.hidden = true;
  box.style.cssText = 'background:#fff;border:1px solid #d6e0e8;border-radius:8px;padding:12px;margin:12px 0;line-height:1.65;overflow-wrap:anywhere';
  (multi?.querySelector(':scope > header') || null)?.after(box) || (box.isConnected || host.prepend(box));
  let dirty = false, stateKey = '', currentBundle = null, currentMap = null, expected = null;
  let epoch = 0, desired = null, inFlight = false, pending = false, timer = null;
  const $ = id => document.getElementById(id);
  function binding() {
    const lang = $('lang')?.value === 'vi' ? 'vi' : 'ko';
    if (multi) {
      const bundle = $('bundleVersions')?.value || '', map = $('history')?.value || '';
      const historical = (bundle && currentBundle !== null && bundle !== String(currentBundle)) ||
        (map && currentMap !== null && map !== currentMap);
      return {photo:multi.dataset.photo,lang,stateKey,bundle,map,dirty,historical:!!historical,expected};
    }
    const a = host.querySelector('a[href*="/report"],#chReport');
    if (!a || a.hidden || a.closest('[hidden]') || !a.getAttribute('href')) return null;
    const url = new URL(a.href, location.href); if (url.origin !== location.origin) return null;
    let m = url.pathname.match(/^\/api\/thread\/inspections\/([a-f0-9-]{36})\/results\/([a-f0-9-]{36})\/report$/);
    if (m) return {photo:m[1],result:m[2],lang,dirty};
    m = url.pathname.match(/^\/api\/inspections\/([a-f0-9-]{36})\/report$/);
    return m && url.searchParams.has('assessment_id') ? {photo:m[1],result:url.searchParams.get('assessment_id'),lang,dirty} : null;
  }
  function valid(b) { return b && !b.dirty && !b.historical && (!multi || (b.expected !== null && b.expected.photo === b.photo)); }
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
    }
    try {
      const response = await window.fetch('/api/operator-summary/'+encodeURIComponent(b.photo)+'?'+q,{cache:'no-store'});
      const html = response.ok ? await response.text() : '';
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
    const response = await previous.apply(this,args);
    if (!response.ok || url.origin !== location.origin || !photo) return response;
    const base = '/api/operator-multi-roi/'+photo;
    const stateResponse = multi && ((url.pathname === base && ['GET','PUT'].includes(method)) ||
      (method === 'POST' && [base+'/confirm',base+'/map'].includes(url.pathname)));
    const threadSave = !multi && ((method === 'PUT' && url.pathname === '/api/thread/inspections/'+photo+'/roi') ||
      (method === 'POST' && url.pathname === '/api/thread/inspections/'+photo+'/confirm'));
    const completed = multi && method === 'POST' &&
      url.pathname === '/api/Team-named-ROI-delegate-v1/'+photo+'/inspect';
    // Read-only /state, /status and display text are deliberately not subscribed.
    if (stateResponse || threadSave || completed) {
      response.clone().json().then(value => {
        if (binding()?.photo !== photo) return;
        if (stateResponse) {
          currentBundle = value.bundle?.revision ?? null;
          currentMap = value.current_mapping?.mapping_id ?? null;
          expected = currentMap && Number.isInteger(value.current_mapping?.bundle_revision) &&
            /^[a-f0-9]{64}$/.test(value.context_sha256 || '') ?
            {photo,mapping:currentMap,revision:value.current_mapping.bundle_revision,context:value.context_sha256} : null;
          stateKey = JSON.stringify([value.context_sha256,value.bundle?.revision,value.bundle?.bundle_digest,
            value.bundle?.confirmation?.confirmation_sha256,value.confirmation_current,currentMap]);
          if (method !== 'GET') dirty = false;
          changed();
        } else if (threadSave) { dirty = false; changed(); }
        else if (value.mapping_current === true && typeof value.mapping_id === 'string') {
          // Completion alone is not a new current binding. Existing base GET/reload supplies it.
          expected = null; stateKey = JSON.stringify(['completed',value.mapping_id]); changed();
        }
      }).catch(()=>{});
    }
    return response; // Original response/errors and the single original request are preserved.
  };
  changed();
})();
