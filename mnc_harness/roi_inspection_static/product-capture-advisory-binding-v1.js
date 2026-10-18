/* Root appends this asset last. Optional advice only: GET, no retry, no global
 * transport wrapper, no original handler replacement, no model/ROI mutation.
 * Manual mode explicitly wraps the existing adopt/loadInspection bindings.
 * Named mode is one readonly registered photo, independent of ROI inspection.
 */
(() => {
  'use strict';
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  const valid = (value, photo) => value?.schema === 'product_capture_advisory_v1' &&
    value.photo === photo && Number.isSafeInteger(value.revision) && value.revision >= 1 &&
    /^[0-9a-f]{64}$/.test(value.image_binding) && /^[0-9a-f]{64}$/.test(value.context_binding) &&
    Array.isArray(value.advisory_codes) && value.advisory_codes.length <= 1 &&
    value.advisory_codes.every(code => code === 'check_contours' || code === 'check_bright_detail');

  // Explicit readonly named-page mode. No private lexical state or installer-v1
  // contract is assumed here. Original #photo keeps its canonical image URL.
  const named = document.querySelector('main[data-photo]');
  if (named) {
    const photo = named.dataset.photo, image = document.getElementById('photo');
    const language = document.getElementById('lang');
    if (!uuid.test(photo) || !image || !language) return;
    const expectedURL = new URL('/api/inspections/' + photo + '/image', location.href).href;
    const words = {
      ko: {title: '촬영 확인',
        check_contours: '사진에서 부품의 윤곽이 잘 보이는지 확인하세요. 윤곽이 흐리면 초점과 카메라 흔들림을 확인한 뒤 다시 촬영하세요.',
        check_bright_detail: '사진의 밝은 부위에서 무늬와 윤곽이 보이는지 확인하세요. 구분하기 어려우면 조명이나 노출을 조정한 뒤 다시 촬영하세요.'},
      vi: {title: 'Kiểm tra ảnh chụp',
        check_contours: 'Hãy kiểm tra xem đường nét của chi tiết có rõ trong ảnh hay không. Nếu đường nét bị mờ, hãy kiểm tra tiêu cự và độ rung của máy ảnh rồi chụp lại.',
        check_bright_detail: 'Hãy kiểm tra xem hoa văn và đường nét có nhìn rõ ở vùng sáng của ảnh hay không. Nếu khó phân biệt, hãy điều chỉnh ánh sáng hoặc độ phơi sáng rồi chụp lại.'}
    };
    if (document.getElementById('productCaptureAdvisoryV1')) return;
    const panel = document.createElement('section');
    panel.id = 'productCaptureAdvisoryV1'; panel.className = 'panel'; panel.hidden = true;
    panel.setAttribute('role', 'status'); panel.setAttribute('aria-live', 'polite');
    document.getElementById('coverage')?.insertAdjacentElement('afterend', panel);
    let result = null, stopped = false;
    const controller = new AbortController();
    const clear = () => { result = null; panel.hidden = true; panel.replaceChildren(); };
    const same = () => !stopped && named.isConnected && named.dataset.photo === photo &&
      document.getElementById('photo') === image && image.src === expectedURL;
    function render() {
      clearPanel();
      if (!same() || !result || !image.complete || image.naturalWidth < 2) return;
      const text = words[language.value === 'vi' ? 'vi' : 'ko'];
      if (!result.advisory_codes.length) return;
      const title = document.createElement('strong'); title.textContent = text.title; panel.append(title);
      for (const code of result.advisory_codes) {
        const p = document.createElement('p'); p.textContent = text[code]; panel.append(p);
      }
      panel.hidden = false;
    }
    function clearPanel() { panel.hidden = true; panel.replaceChildren(); }
    function stop() { stopped = true; controller.abort(); clear(); }
    const observer = new MutationObserver(records => {
      // Initial source assignment may occur after this script; only a different
      // nonempty source/identity invalidates the fixed photo. No re-query.
      if (!named.isConnected || document.getElementById('photo') !== image ||
          named.dataset.photo !== photo || (image.getAttribute('src') && image.src !== expectedURL)) stop();
      else if (records.some(record => record.type === 'attributes')) render();
    });
    observer.observe(named, {attributes: true, attributeFilter: ['data-photo'], childList: true, subtree: true});
    observer.observe(image, {attributes: true, attributeFilter: ['src']});
    language.addEventListener('change', render); image.addEventListener('load', render);
    image.addEventListener('error', stop);
    window.addEventListener('pagehide', () => { stop(); observer.disconnect(); }, {once: true});
    fetch('/api/product-capture-advisory/' + encodeURIComponent(photo),
      {method: 'GET', cache: 'no-store', signal: controller.signal})
      .then(response => response.status === 200 ? response.json() : null)
      .then(value => { if (!stopped && valid(value, photo)) { result = value; render(); } })
      .catch(() => clear());
    return;
  }

  // No-op on the protected Team landing (which has no upload controls).
  if (!document.getElementById('file') || !document.getElementById('upload') ||
      !document.getElementById('language') || typeof window.installProductCaptureAdvisoryV1 !== 'function' ||
      typeof adopt !== 'function' || typeof loadInspection !== 'function' || typeof state === 'undefined') return;
  let serial = 0, last = null;
  // No automatic retry, even after a failed optional GET. Bound session memory;
  // after 256 distinct bindings further advice is simply omitted until reload.
  const attempted = new Map();
  const ui = window.installProductCaptureAdvisoryV1({
    getCurrentPhotoKey: () => state?.inspection?.id || null,
    getLanguage: () => lang
  });
  const clear = () => { serial++; last = null; ui.clear(); };
  const signature = value => JSON.stringify([value?.inspection?.id, value?.inspection?.revision,
    value?.inspection?.image_url, value?.roi?.roi_version, value?.roi?.roi_sha256,
    value?.roi?.view, value?.roi?.product_key]);
  function schedule() {
    const snapshot = state, ins = snapshot?.inspection, roi = snapshot?.roi;
    if (!ins || !roi || !uuid.test(ins.id) || dirty) { clear(); return; }
    const key = signature(snapshot);
    if (last === key) { ui.refresh(); return; }
    clear(); last = key;
    const attempt = serial, ticket = ui.startPhoto(ins.id), loadSerial = imageLoadSerial;
    if (attempted.has(key)) {
      const cached = attempted.get(key);
      if (cached && state === snapshot && !dirty) ui.complete(ticket, cached);
      return;
    }
    if (attempted.size >= 256) return;
    attempted.set(key, null);
    const query = new URLSearchParams({revision: ins.revision, roi_version: roi.roi_version,
      roi_sha256: roi.roi_sha256, view: roi.view, product_key: roi.product_key});
    fetch('/api/product-capture-advisory/' + encodeURIComponent(ins.id) + '?' + query,
      {method: 'GET', cache: 'no-store'})
      .then(response => response.status === 200 ? response.json() : null)
      .then(value => {
        if (valid(value, ins.id) && value.revision === ins.revision && value.roi_version === roi.roi_version) {
          attempted.set(key, value);
        }
        if (attempt !== serial || state !== snapshot || imageLoadSerial !== loadSerial || dirty ||
            signature(state) !== key || !valid(value, ins.id) || value.revision !== ins.revision ||
            value.roi_version !== roi.roi_version) return;
        ui.complete(ticket, value);
      }).catch(() => { if (attempt === serial) ui.clear(); });
  }
  const originalAdopt = adopt;
  adopt = function(...args) { clear(); const result = originalAdopt.apply(this, args); schedule(); return result; };
  const originalLoad = loadInspection;
  loadInspection = async function(...args) { clear(); return await originalLoad.apply(this, args); };
  const originalMarkROI = markROI;
  markROI = function(...args) { clear(); return originalMarkROI.apply(this, args); };
  // Clear before edits/transitions. No auto-query after failure or language change.
  for (const id of ['file', 'upload', 'partNumber', 'view', 'rrVersion', 'rrApply',
                    'rrNewPhoto', 'rrLoadPhoto', 'applyPreset']) {
    const node = document.getElementById(id);
    if (node) for (const event of ['input', 'change', 'click']) node.addEventListener(event, clear, true);
  }
  document.getElementById('language').addEventListener('change', () => ui.refresh());
  window.addEventListener('pagehide', clear, {once: true});
  if (state) schedule();
})();
