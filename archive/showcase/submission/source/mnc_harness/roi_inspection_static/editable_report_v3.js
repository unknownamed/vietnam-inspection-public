/* Optional operator-authored report revisions; never invokes an inspection. */
(() => {
  'use strict';
  const lang = () => (document.documentElement.lang === 'vi' ? 'vi' : 'ko');
  const labels = {
    ko: {edit:'보고서 편집', original:'원본 분석', revision:'리비전', saved:'저장했습니다.', error:'저장하지 못했습니다. 입력을 유지했습니다. 다시 열어 저장 이력을 확인하세요.', load:'보고서를 열지 못했습니다. 연결을 확인한 뒤 다시 여세요.', busy:'저장 중…'},
    vi: {edit:'Chỉnh sửa báo cáo', original:'Phân tích gốc', revision:'Phiên bản', saved:'Đã lưu.', error:'Chưa lưu được. Nội dung đã nhập vẫn được giữ. Mở lại để kiểm tra lịch sử lưu.', load:'Không mở được báo cáo. Kiểm tra kết nối rồi mở lại.', busy:'Đang lưu…'}
  };
  const editor = document.getElementById('er-form');
  if (!editor) {
    let binding = null;
    const manual = !!document.getElementById('chReport');
    const allowed = (photo, result, current) => !manual || !!(binding && binding.ready && !binding.loading && !binding.dirty && binding.photo === photo && (!current || binding.assessment === result));
    let syncing = false;
    const addLinks = () => {
      if (syncing) return; syncing = true;
      try {
        if (!manual && document.getElementById('inspect')) {
          for (const detail of document.querySelectorAll('#result details')) detail.remove();
          document.querySelectorAll('#recent option').forEach((option,index) => {
            const before=option.textContent;
            if (/^[a-f0-9]{8} · /i.test(before)) {
              option.dataset.readableSuffix=before.slice(8);
            }
            if (option.dataset.readableSuffix) {
              const text=(lang()==='vi'?'Ảnh kiểm tra ':'검사 사진 ')+index+option.dataset.readableSuffix;
              if (option.textContent!==text) option.textContent=text;
            }
          });
        }
        let historyBox = document.getElementById('er-history-editor-links');
        const history = document.getElementById('chHistory');
        if (manual && history && !historyBox) {
          historyBox = document.createElement('div'); historyBox.id = 'er-history-editor-links';
          history.insertAdjacentElement('afterend', historyBox);
        }
        const historyKeys = new Set();
        for (const link of document.querySelectorAll('a[href]')) {
          if (link.classList.contains('editable-report-action')) continue;
          const sibling = link.nextElementSibling?.classList.contains('editable-report-action') ? link.nextElementSibling : null;
          const u = new URL(link.href, location.href);
          if (u.origin !== location.origin) continue;
          const thread = u.pathname.match(/^\/api\/thread\/inspections\/([a-f0-9-]+)\/results\/([a-f0-9-]+)\/report$/i);
          const image = u.pathname.match(/^\/api\/inspections\/([a-f0-9-]+)\/report$/i);
          const result = thread ? thread[2] : u.searchParams.get('assessment_id');
          const photo = (thread || image)?.[1];
          if (!photo || !result) {if (sibling) sibling.remove(); continue;}
          const inHistory = !!(manual && history && history.contains(link));
          const valid = allowed(photo, result, !inHistory) && !link.hidden && link.getAttribute('aria-disabled') !== 'true';
          if (!valid) {if (sibling) sibling.remove(); continue;}
          const language = u.searchParams.get('lang') === 'vi' ? 'vi' : 'ko';
          const href = '/editable-reports/' + encodeURIComponent(photo) + '/' + encodeURIComponent(result) + '?lang=' + language;
          let a;
          if (inHistory) {
            if (sibling) sibling.remove();
            historyKeys.add(result);
            a = [...historyBox.querySelectorAll('a')].find(x => x.dataset.result === result);
            if (!a) {a = document.createElement('a');a.dataset.result = result;historyBox.append(a);}
          } else a = sibling || document.createElement('a');
          const text = labels[language].edit + (inHistory && link.dataset.when ? ' · ' + link.dataset.when : '');
          if (a.textContent !== text) a.textContent = text;
          if (a.getAttribute('href') !== href) a.setAttribute('href', href);
          a.target = '_blank'; a.rel = 'noopener'; a.className = 'editable-report-action';
          a.style.cssText = 'display:inline-flex;align-items:center;min-height:44px;padding:8px 16px;margin:4px;border:1px solid currentColor;border-radius:6px;white-space:normal;line-height:1.4';
          if (!a.isConnected) link.insertAdjacentElement('afterend', a);
        }
        // No editor anchor lives inside #chHistory; its original timestamp renderer
        // only sees its original report links. Remove detached or stale actions.
        if (historyBox) {
          for (const a of historyBox.querySelectorAll('a')) if (!historyKeys.has(a.dataset.result)) a.remove();
          const hide = historyBox.childElementCount === 0;
          if (historyBox.hidden !== hide) historyBox.hidden = hide;
        }
        for (const a of document.querySelectorAll('.editable-report-action')) {
          if (a.parentElement === historyBox) continue;
          const previous = a.previousElementSibling;
          if (!previous || !previous.getAttribute('href') || previous.hidden) a.remove();
        }
      } finally {syncing = false;}
    };
    window.__editableReportBindingV3 = value => {binding = value; addLinks();};
    new MutationObserver(addLinks).observe(document.body, {childList:true, subtree:true, attributes:true, attributeFilter:['href','hidden','aria-disabled']});
    addLinks(); return;
  }
  const l = new URL(location.href).searchParams.get('lang') === 'vi' ? 'vi' : 'ko';
  const text = labels[l], fields = ['observations','cause_review','actions','responsible','remarks'];
  const parts = location.pathname.split('/').filter(Boolean);
  const base = '/api/editable-reports/' + encodeURIComponent(parts[1]) + '/' + encodeURIComponent(parts[2]);
  const select = document.getElementById('er-revisions');
  const status = document.getElementById('er-status'), button = editor.querySelector('button[type=submit]');
  let rows = [], loadedRevision = 0, selectedRevision = 0, dirty = false;
  document.getElementById('er-lang').value = l;
  document.getElementById('er-lang').onchange = e => {
    if (dirty && !confirm(l === 'ko' ? '저장하지 않은 입력을 닫으시겠습니까?' : 'Đóng nội dung chưa lưu?')) { e.target.value = l; return; }
    const u = new URL(location.href); u.searchParams.set('lang',e.target.value); location.href = u;
  };
  const show = revision => {
    const row = rows.find(r => r.revision === revision);
    for (const k of fields) editor.elements[k].value = row ? row.fields[k] : '';
    editor.elements.author.value = row ? row.author : '';
    const url = base + '/preview?lang=' + l + '&revision=' + revision;
    document.getElementById('er-preview').href = url; selectedRevision = revision;
    loadedRevision = rows.length; dirty = false;
  };
  const render = () => {
    select.replaceChildren();
    for (const row of [{revision:0}, ...rows]) {
      const option = document.createElement('option'); option.value = row.revision;
      option.textContent = row.revision ? text.revision + ' ' + row.revision + ' · ' + row.author + ' · ' + row.created_UTC : text.original;
      select.append(option);
    }
    select.value = rows.length; show(rows.length);
  };
  async function read() {
    const response = await fetch(base, {cache:'no-store'});
    if (!response.ok) throw Error('read'); rows = (await response.json()).revisions; render();
  }
  select.onchange = () => {
    if (dirty && !confirm(l === 'ko' ? '저장하지 않은 입력을 닫으시겠습니까?' : 'Đóng nội dung chưa lưu?')) { select.value = String(selectedRevision); return; }
    show(Number(select.value));
  };
  editor.addEventListener('input', () => {dirty = true;});
  editor.onsubmit = async e => {
    e.preventDefault(); if (button.disabled) return;
    const payload = {expected_revision:loadedRevision,author:editor.elements.author.value,fields:{}};
    for (const k of fields) payload.fields[k] = editor.elements[k].value;
    button.disabled = true; status.textContent = text.busy;
    try {
      const r = await fetch(base, {method:'POST',headers:{'Content-Type':'application/json','X-Editable-Report':'1'},body:JSON.stringify(payload)});
      if (!r.ok) throw Error('save'); rows = (await r.json()).revisions; render(); status.textContent = text.saved;
    } catch (_) {status.textContent = text.error;}
    finally {button.disabled = false;}
  };
  document.getElementById('er-print').onclick = () => {
    if (dirty) {status.textContent = l === 'ko' ? '입력을 저장한 뒤 인쇄하세요.' : 'Lưu nội dung trước khi in.'; return;}
    window.open(document.getElementById('er-preview').href, '_blank', 'noopener');
    status.textContent = document.getElementById('er-preview-help').textContent;
  };
  window.addEventListener('beforeunload', e => {if (dirty) {e.preventDefault(); e.returnValue='';}});
  read().catch(() => {status.textContent=text.load; button.disabled=true;});
})();
