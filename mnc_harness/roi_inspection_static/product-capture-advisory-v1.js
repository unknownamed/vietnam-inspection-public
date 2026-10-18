/* Explicit display-only installer. No decoder, network, model call or verdict.
 * Caller contract: startPhoto(key) immediately after changing current registered
 * photo, then complete(ticket, helperResult). Call clear() BEFORE every history,
 * reference/product or photo transition, including failed transitions. Existing
 * upload hooks clear automatically; they never replace existing event handlers.
 * getCurrentPhotoKey() must return the active registered key, or null.
 */
(() => {
  'use strict';
  const words = {
    ko: {
      title: '촬영 확인',
      check_contours: '사진에서 부품의 윤곽이 잘 보이는지 확인하세요. 윤곽이 흐리면 초점과 카메라 흔들림을 확인한 뒤 다시 촬영하세요.',
      check_bright_detail: '사진의 밝은 부위에서 무늬와 윤곽이 보이는지 확인하세요. 구분하기 어려우면 조명이나 노출을 조정한 뒤 다시 촬영하세요.'
    },
    vi: {
      title: 'Kiểm tra ảnh chụp',
      check_contours: 'Hãy kiểm tra xem đường nét của chi tiết có rõ trong ảnh hay không. Nếu đường nét bị mờ, hãy kiểm tra tiêu cự và độ rung của máy ảnh rồi chụp lại.',
      check_bright_detail: 'Hãy kiểm tra xem hoa văn và đường nét có nhìn rõ ở vùng sáng của ảnh hay không. Nếu khó phân biệt, hãy điều chỉnh ánh sáng hoặc độ phơi sáng rồi chụp lại.'
    }
  };

  function install({getCurrentPhotoKey, getLanguage} = {}) {
    const file = document.getElementById('file');
    const upload = document.getElementById('upload');
    const input = file || upload;
    const language = document.getElementById('language') || document.getElementById('lang');
    if (!input || input.type !== 'file' || !upload ||
        typeof getCurrentPhotoKey !== 'function' ||
        (getLanguage !== undefined && typeof getLanguage !== 'function')) {
      throw new Error('capture_advisory_explicit_upload_contract');
    }
    if (document.getElementById('productCaptureAdvisoryV1')) {
      throw new Error('capture_advisory_already_installed');
    }
    const panel = document.createElement('section');
    panel.id = 'productCaptureAdvisoryV1';
    panel.className = 'panel'; panel.hidden = true;
    panel.setAttribute('role', 'status'); panel.setAttribute('aria-live', 'polite');
    upload.insertAdjacentElement('afterend', panel);
    let generation = 0, active = null, codes = [], disposed = false;
    const listeners = [];
    const currentKey = () => getCurrentPhotoKey();
    function clear() {
      generation++; active = null; codes = [];
      panel.hidden = true; panel.replaceChildren();
    }
    function render() {
      if (disposed || !active || active.photoKey !== currentKey()) {
        clear(); return;
      }
      const lang = (getLanguage ? getLanguage() : language?.value) === 'vi' ? 'vi' : 'ko';
      panel.replaceChildren(); panel.hidden = codes.length === 0;
      if (panel.hidden) return;
      const title = document.createElement('strong');
      title.textContent = words[lang].title; panel.append(title);
      for (const code of codes) {
        const paragraph = document.createElement('p');
        paragraph.textContent = words[lang][code]; panel.append(paragraph);
      }
    }
    function listen(node, event, callback) {
      node.addEventListener(event, callback, true);
      listeners.push([node, event, callback]);
    }
    listen(input, 'change', clear);
    // Manual UI #upload is a button. Thread UI #upload is the file input.
    if (upload !== input) listen(upload, 'click', clear);
    if (language) listen(language, 'change', render);
    return Object.freeze({
      clear,
      startPhoto(photoKey) {
        clear();
        if (disposed || typeof photoKey !== 'string' || !photoKey || photoKey !== currentKey()) {
          return null;
        }
        active = Object.freeze({photoKey, generation});
        return active;
      },
      complete(ticket, result) {
        if (disposed || !ticket || ticket !== active || ticket.generation !== generation) return false;
        if (ticket.photoKey !== currentKey()) { clear(); return false; }
        if (!result || result.schema !== 'product_capture_advisory_v1' ||
            !Array.isArray(result.advisory_codes) || result.advisory_codes.length > 1 ||
            result.advisory_codes.some(code => code !== 'check_contours' && code !== 'check_bright_detail')) {
          clear(); return false;
        }
        codes = result.advisory_codes.slice(); render(); return true;
      },
      refresh: render,
      dispose() {
        clear(); disposed = true;
        for (const [node, event, callback] of listeners) node.removeEventListener(event, callback, true);
        panel.remove();
      }
    });
  }
  window.installProductCaptureAdvisoryV1 = install;
})();
