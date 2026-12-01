/* Explicit server query cancellation. Network abort never establishes cleanup. */
(() => {
  'use strict';
  if (window.__productQueryCancelV1) return;
  window.__productQueryCancelV1 = true;
  const originalFetch = window.fetch.bind(window);
  let active = null, polling = false;
  let displayedState = null;
  try { active = JSON.parse(sessionStorage.getItem('product-query-cancel-v1') || 'null'); } catch (_) {}
  const remember = () => { try {
    if (active) sessionStorage.setItem('product-query-cancel-v1', JSON.stringify(active));
    else sessionStorage.removeItem('product-query-cancel-v1');
  } catch (_) {} };
  const ko = () => (document.getElementById('lang')?.value || document.getElementById('language')?.value || document.documentElement.lang || 'ko') !== 'vi';
  const text = {
    running: ['검사 중', 'Đang kiểm tra'],
    reserved: ['검사 준비 중', 'Đang chuẩn bị kiểm tra'],
    cancelling: ['취소 중 · 실행 정리를 기다립니다.', 'Đang hủy · Chờ hoàn tất thu dọn.'],
    cancelled: ['취소 완료 · 영역을 수정하고 다시 확정한 뒤 재검사하세요.', 'Đã hủy · Sửa và xác nhận lại vùng để kiểm tra lại.'],
    complete: ['검사 완료', 'Đã hoàn tất kiểm tra'],
    failed_closed: ['실행 종료 · 원 기록을 보존했습니다. 새 확정 후 재검사하세요.', 'Đã kết thúc · Đã lưu biên bản. Xác nhận mới để kiểm tra lại.'],
    blocked_unverified_closure: ['정리 확인 대기 · 새 검사를 시작할 수 없습니다.', 'Chờ xác minh thu dọn · Chưa thể bắt đầu kiểm tra mới.'],
    unknown: ['연결 확인 중 · 실행 종료 여부를 확인하지 못했습니다.', 'Đang kiểm tra kết nối · Chưa xác minh được việc kết thúc.'],
    button: ['검사 취소', 'Hủy kiểm tra']
  };
  function panel() {
    let p = document.getElementById('product-query-cancel-panel');
    if (!p) {
      p = document.createElement('section'); p.id = 'product-query-cancel-panel'; p.className = 'panel';
      const status = document.createElement('p'); status.id = 'product-query-cancel-status'; status.setAttribute('role', 'status');
      const b = document.createElement('button'); b.type = 'button'; b.id = 'product-query-cancel-button';
      b.addEventListener('click', cancel); p.append(status, b); (document.querySelector('main') || document.body).append(p);
    }
    return p;
  }
  function show(state) {
    displayedState = state;
    panel();
    document.getElementById('product-query-cancel-status').textContent = (text[state] || text.unknown)[ko() ? 0 : 1];
    const b = document.getElementById('product-query-cancel-button'); b.textContent = text.button[ko() ? 0 : 1];
    b.disabled = !active || !['reserved', 'running'].includes(active.state);
  }
  function binding(row) { return {token: row.token, inspection_id: row.inspection_id, revision: row.revision, session_id: row.session_id}; }
  async function control(path, value) {
    const r = await originalFetch('/api/product-query/' + path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(value)});
    const data = await r.json(); if (!r.ok) throw new Error('product_query_control_rejected'); return data;
  }
  async function poll() {
    if (polling || !active) return;
    polling = true;
    try {
      while (active) {
        try {
          const row = await control('status', binding(active)); active = row; remember(); show(row.state);
          if (['cancelled', 'complete', 'failed_closed'].includes(row.state) && row.closure_verified === true) { active = null; remember(); break; }
        } catch (_) { show('unknown'); }
        await new Promise(resolve => setTimeout(resolve, 750));
      }
    } finally { polling = false; }
  }
  async function cancel() {
    if (!active || !['reserved', 'running'].includes(active.state)) return;
    // Read the current server session first; a stale cancel never signals a different session.
    try {
      active = await control('status', binding(active));
      active = await control('cancel', binding(active)); remember(); show(active.state); poll();
    } catch (_) { show('unknown'); poll(); }
  }
  window.fetch = async function (input, init) {
    const url = new URL(typeof input === 'string' ? input : input.url, location.href);
    const method = (init?.method || (typeof input !== 'string' ? input.method : 'GET') || 'GET').toUpperCase();
    const matched = url.origin === location.origin && method === 'POST' && (
      url.pathname.match(/^\/api\/inspections\/([^/]+)\/(casting-image-analyze|surface-location-analyze)$/) ||
      url.pathname.match(/^\/api\/thread\/inspections\/([^/]+)\/(inspect)$/));
    if (!matched) return originalFetch(input, init);
    if (active) throw new Error(ko() ? '현재 검사의 종료 확인을 기다리세요.' : 'Hãy chờ xác minh kết thúc kiểm tra hiện tại.');
    const CAS = JSON.parse(init?.body || '{}');
    const kind = matched[2] === 'inspect' ? 'thread' : matched[2] === 'surface-location-analyze' ? 'surface' : 'casting';
    let row = await control('begin', {kind, inspection_id: decodeURIComponent(matched[1]), CAS});
    if (!row.token) return originalFetch(input, init); // Already retained exact binding; no new query.
    active = row; remember(); show(row.state); poll();
    const headers = new Headers(init?.headers || (typeof input !== 'string' ? input.headers : undefined));
    headers.set('X-Product-Query-Token', row.token);
    // Keep caller's signal; AbortError leaves status polling alive and is never a STOP.
    return originalFetch(input, {...init, headers});
  };
  for (const id of ['lang', 'language']) document.getElementById(id)?.addEventListener('change', () => {
    if (displayedState) show(displayedState);
  });
  if (active) { show(active.state); poll(); }
})();
