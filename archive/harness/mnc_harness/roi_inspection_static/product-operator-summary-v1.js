/* Optional GET-only summary. No POST/retry/query or access to legacy closures. */
(() => {
  'use strict';
  if (window.__operatorSummaryV1) return;
  window.__operatorSummaryV1 = true;
  let epoch = 0, timer = null, locallyDirty = false;
  const box = document.createElement('div');
  box.id = 'operatorSummaryV1';
  box.style.cssText = 'background:#fff;border:1px solid #d6e0e8;border-radius:8px;padding:12px;margin:12px 0;line-height:1.65;overflow-wrap:anywhere';
  box.hidden = true;
  const multi = document.querySelector('main[data-photo]');
  const host = multi || document.querySelector('#result') || document.querySelector('#chDecision')?.parentElement;
  if (!host) return;
  host.prepend(box);
  function binding() {
    const lang = document.querySelector('#lang')?.value === 'vi' ? 'vi' : 'ko';
    if (multi) return {photo: multi.dataset.photo, lang};
    const root = document.querySelector('#result') || document.querySelector('#chDecision')?.parentElement;
    const a = root?.querySelector('a[href*="/report"],#chReport');
    if (!a || a.hidden || a.closest('[hidden]') || !a.getAttribute('href')) return null;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return null;
    let m = url.pathname.match(/^\/api\/thread\/inspections\/([a-f0-9-]{36})\/results\/([a-f0-9-]{36})\/report$/);
    if (m) return {photo: m[1], result: m[2], lang};
    m = url.pathname.match(/^\/api\/inspections\/([a-f0-9-]{36})\/report$/);
    return m && url.searchParams.has('assessment_id') ? {photo:m[1], result:url.searchParams.get('assessment_id'), lang} : null;
  }
  async function refresh() {
    const own = ++epoch; box.hidden = true; box.replaceChildren();
    if (!box.isConnected) host.prepend(box);
    if (locallyDirty) return;
    const b = binding(); if (!b) return;
    const q = new URLSearchParams({lang:b.lang}); if (b.result) q.set('result_id', b.result);
    try {
      const r = await fetch('/api/operator-summary/'+encodeURIComponent(b.photo)+'?'+q, {cache:'no-store'});
      if (!r.ok || own !== epoch || JSON.stringify(binding()) !== JSON.stringify(b)) return;
      const html = await r.text();
      if (own !== epoch || JSON.stringify(binding()) !== JSON.stringify(b)) return;
      box.innerHTML = html; box.hidden = !html;
    } catch (_) { /* Preserve original connection/error handling; no stale summary. */ }
  }
  function schedule() { ++epoch; box.hidden = true; clearTimeout(timer); timer = setTimeout(refresh, 100); }
  const observer = new MutationObserver(rows => {
    if (rows.some(r => r.target !== box && !box.contains(r.target))) schedule();
  });
  observer.observe(host, {subtree:true, childList:true, attributes:true, attributeFilter:['href','hidden','data-photo']});
  document.querySelector('#lang')?.addEventListener('change', schedule);
  // Editing invalidates immediately; a server GET must qualify the new current binding.
  host.addEventListener('input', () => { locallyDirty = true; ++epoch; box.hidden = true; clearTimeout(timer); });
  host.addEventListener('pointerdown', e => { if (e.target.closest('#overlay,.numeric')) { locallyDirty = true; ++epoch; box.hidden = true; clearTimeout(timer); } });
  const previousFetch = window.fetch;
  window.fetch = async function(...args) {
    const response = await previousFetch.apply(this, args);
    const request = args[0], options = args[1] || {};
    const url = new URL(typeof request === 'string' || request instanceof URL ? request : request.url, location.href);
    const method = String(options.method || request?.method || 'GET').toUpperCase();
    // Observe the same response; never add a request or change errors/payloads.
    if (response.ok && url.origin === location.origin &&
        ((method === 'PUT' && /^\/api\/(operator-multi-roi\/[a-f0-9-]{36}|thread\/inspections\/[a-f0-9-]{36}\/roi)$/.test(url.pathname)) ||
         (method === 'POST' && /^\/api\/(operator-multi-roi\/[a-f0-9-]{36}|thread\/inspections\/[a-f0-9-]{36})\/confirm$/.test(url.pathname)))) {
      locallyDirty = false; schedule();
    }
    return response;
  };
  schedule();
})();
