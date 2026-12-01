// Presentation only. Preserve ROI editing, execution gates and API values.
Object.assign(words.ko, {
  subtitle: '부품 검사', observations: '의심 위치',
  modelNote: '확정한 검사 영역을 분석합니다.', pending: '개발 검사 · 작업자 검토 필수',
  modelSuspect: '검출 의심 위치', resultDetail: '위치 · 판정 근거',
  developmentScope: '공개 자료 개발 검사 · 작업자 검토 필수',
  pilotScope: '등록된 검사 범위 · 작업자 검토 필수'
});
Object.assign(words.vi, {
  subtitle: 'Kiểm tra chi tiết', observations: 'Vị trí nghi ngờ',
  modelNote: 'Phân tích vùng kiểm tra đã xác nhận.', pending: 'Kiểm tra phát triển · Cần người vận hành xem xét',
  modelSuspect: 'Vị trí phát hiện nghi ngờ', resultDetail: 'Vị trí · Căn cứ đánh giá',
  developmentScope: 'Kiểm tra phát triển trên dữ liệu công khai · Cần người vận hành xem xét',
  pilotScope: 'Phạm vi kiểm tra đã đăng ký · Cần người vận hành xem xét'
});
const companyDisplayRender = render;
render = function () {
  companyDisplayRender();
  // Empty machine output stays empty. Required edit/confirm controls remain.
  if (!$('findings').children.length && !observations.length) $('findings').textContent = '';
  if (!$('regions').children.length && !regions.length) $('regions').textContent = '';
};
translate();
