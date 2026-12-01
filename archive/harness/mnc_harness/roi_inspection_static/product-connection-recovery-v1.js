// Display-only transport recovery: never retry a mutation or report cancellation.
(() => {
  const text = {
    ko: {failed: '서버 연결 또는 응답을 확인하지 못했습니다. 현재 입력은 유지됩니다. 저장 상태를 확인하십시오.',
      check: '연결 확인', checking: '연결 확인 중', restored: '서버 연결을 확인했습니다. 사진을 다시 선택하여 저장 상태를 확인하십시오.'},
    vi: {failed: 'Không xác minh được kết nối hoặc phản hồi máy chủ. Nội dung nhập được giữ nguyên. Hãy kiểm tra trạng thái lưu.',
      check: 'Kiểm tra kết nối', checking: 'Đang kiểm tra kết nối', restored: 'Đã xác minh kết nối máy chủ. Chọn lại ảnh để kiểm tra trạng thái lưu.'}
  };
  const anchor = document.getElementById('message');
  if (!anchor || typeof api !== 'function') throw new Error('connection_recovery_manual_ROI_contract');
  const panel = document.createElement('section');
  panel.id = 'productConnectionRecoveryV1'; panel.hidden = true;
  panel.setAttribute('role', 'alert'); panel.setAttribute('aria-live', 'polite');
  const notice = document.createElement('p'), button = document.createElement('button');
  button.type = 'button'; button.className = 'button secondary';
  panel.append(notice, button); anchor.insertAdjacentElement('afterend', panel);
  let status = 'failed', checking = false, generation = 0;
  const language = () => typeof lang === 'string' && lang === 'vi' ? 'vi' : 'ko';
  function render() {
    const words = text[language()]; notice.textContent = words[status];
    button.textContent = words[checking ? 'checking' : 'check']; button.disabled = checking;
  }
  const previous = api;
  api = async function(...args) {
    try { return await previous(...args); }
    catch (error) {
      // Existing HTTP/validation errors already have their own localized message.
      if (error instanceof TypeError || error instanceof SyntaxError) {
        generation++; status = 'failed'; panel.hidden = false; render();
      }
      throw error;
    }
  };
  button.onclick = async () => {
    if (checking) return;
    checking = true; const attempt = ++generation; render();
    try {
      // GET only. No upload, ROI write, inspection, abort or automatic retry.
      const response = await fetch('/api/config', {method: 'GET', cache: 'no-store'});
      if (!response.ok) throw new Error('connection_check_failed');
      const value = await response.json();
      if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('connection_check_invalid');
      if (attempt === generation) status = 'restored';
    } catch { if (attempt === generation) status = 'failed'; }
    finally { checking = false; render(); }
  };
  document.getElementById('language')?.addEventListener('change', render);
  render();
})();
