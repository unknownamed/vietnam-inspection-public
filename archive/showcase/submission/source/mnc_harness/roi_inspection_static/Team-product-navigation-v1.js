/* Optional named-photo navigation only. No fetch, storage, model, server launch,
 * original action clicks, draft changes or same-tab registration navigation. */
(() => {
  'use strict';
  const main = document.querySelector('main[data-photo]');
  const photo = main?.dataset.photo;
  if (!main || typeof photo !== 'string' ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(photo) ||
      location.pathname !== '/operator-multi-roi/' + photo ||
      document.getElementById('TeamProductNavigationV1')) return;
  const $ = id => document.getElementById(id);
  if (!$('lang') || !$('regionName') || !$('report') || !$('reportPanel')) return;
  const words = {
    ko: {
      label:'검사 화면 이동',edit:'현재 사진의 부위 편집',report:'현재 사진의 결과 · 보고서',back:'품목 · 사진 등록으로',
      warning:'사진 등록은 새 탭에서 열립니다. 현재 사진·영역·작성 중인 보고서는 이 탭에 유지됩니다. 이 탭을 닫기 전에 영역과 보고서 의견을 저장하세요. 실행 중인 검사는 이 이동으로 취소되지 않습니다.',
      open:'새 탭에서 사진 등록 열기',stay:'현재 사진 계속 작업',
      reportAction:'저장된 결과는 기존 “부위 보고서” 버튼에서 여세요. 이 이동 버튼은 검사를 실행하거나 보고서 수정을 저장하지 않습니다.'
    },
    vi: {
      label:'Chuyển màn hình kiểm tra',edit:'Sửa các vùng của ảnh hiện tại',report:'Kết quả · Báo cáo của ảnh hiện tại',back:'Về đăng ký sản phẩm · Ảnh',
      warning:'Màn hình đăng ký ảnh mở trong thẻ mới. Ảnh, các vùng và báo cáo đang soạn vẫn ở thẻ này. Lưu vùng và ý kiến báo cáo trước khi đóng thẻ này. Việc chuyển màn hình không hủy yêu cầu kiểm tra đang chạy.',
      open:'Mở đăng ký ảnh trong thẻ mới',stay:'Tiếp tục ảnh hiện tại',
      reportAction:'Mở kết quả đã lưu bằng nút “Báo cáo theo vùng” hiện có. Nút chuyển màn hình này không chạy kiểm tra hoặc lưu nội dung sửa báo cáo.'
    }
  };
  const language = () => $('lang').value === 'vi' ? 'vi' : 'ko';
  const text = key => words[language()][key];
  const container = document.createElement('section'); container.id = 'TeamProductNavigationV1';
  const nav = document.createElement('nav');
  const edit = document.createElement('button'), report = document.createElement('button'), back = document.createElement('button');
  edit.type = report.type = back.type = 'button';
  edit.id = 'TeamProductNavigationEdit'; report.id = 'TeamProductNavigationReport'; back.id = 'TeamProductNavigationBack';
  nav.append(edit,report,back);
  const disclosure = document.createElement('div'); disclosure.id = 'TeamProductNavigationReturn'; disclosure.hidden = true;
  const warning = document.createElement('p'), open = document.createElement('a'), stay = document.createElement('button');
  warning.id = 'TeamProductNavigationWarning';
  open.id = 'TeamProductNavigationOpen'; open.href = '/photo-registration'; open.target = '_blank'; open.rel = 'noopener noreferrer';
  stay.id = 'TeamProductNavigationStay'; stay.type = 'button';
  disclosure.append(warning,open,stay);
  back.setAttribute('aria-controls',disclosure.id); back.setAttribute('aria-expanded','false');
  const status = document.createElement('p'); status.id = 'TeamProductNavigationStatus'; status.setAttribute('role','status'); status.setAttribute('aria-live','polite');
  container.append(nav,disclosure,status);
  const header = main.querySelector('header');
  if (header) header.after(container); else main.prepend(container);
  const style = document.createElement('style');
  style.textContent = '#TeamProductNavigationV1{border:1px solid #e6e1de;border-left:4px solid #e35929;background:#fff;color:#231f20;padding:12px 16px;margin:12px 0}#TeamProductNavigationV1 nav{display:flex;flex-wrap:wrap;gap:8px}#TeamProductNavigationV1 button,#TeamProductNavigationV1 a{display:inline-block;min-height:46px;box-sizing:border-box;padding:10px 14px;border:1px solid #cec6c1;border-radius:5px;background:#fff;color:#b94014;font:inherit;line-height:1.5;text-decoration:none;cursor:pointer}#TeamProductNavigationV1 [hidden]{display:none!important}#TeamProductNavigationV1 p:empty{display:none}#TeamProductNavigationReturn{margin-top:12px}#TeamProductNavigationReturn a{margin-right:8px}#TeamProductNavigationV1 :focus-visible{outline:3px solid #2764a5;outline-offset:3px}@media print{#TeamProductNavigationV1{display:none!important}}';
  document.head.append(style);
  let reportHint = false;
  function render() {
    nav.setAttribute('aria-label',text('label'));
    edit.textContent = text('edit'); report.textContent = text('report'); back.textContent = text('back');
    warning.textContent = text('warning'); open.textContent = text('open'); stay.textContent = text('stay');
    status.textContent = reportHint ? text('reportAction') : '';
  }
  function focus(target) {
    target.scrollIntoView({block:'center'});
    if (!target.hasAttribute('tabindex') && target.tagName !== 'BUTTON' && target.tagName !== 'INPUT') target.setAttribute('tabindex','-1');
    target.focus({preventScroll:true});
  }
  edit.addEventListener('click', () => {
    reportHint = false; render();
    const target = !$('regionName').disabled ? $('regionName') : $('add');
    if (target && !target.disabled) focus(target);
  });
  report.addEventListener('click', () => {
    if (!$('reportPanel').hidden) { reportHint = false; render(); focus($('reportPanel')); }
    else { reportHint = true; render(); if (!$('report').disabled) focus($('report')); else focus(status); }
  });
  back.addEventListener('click', () => {
    disclosure.hidden = false; back.setAttribute('aria-expanded','true'); focus(warning);
  });
  stay.addEventListener('click', () => {
    disclosure.hidden = true; back.setAttribute('aria-expanded','false'); focus(back);
  });
  $('lang').addEventListener('change',render);
  render();
})();
