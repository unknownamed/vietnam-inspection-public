// Scoped selected-model information; reuses the original ROI editor.
const selectedProfile = document.createElement('section');
selectedProfile.className = 'roi-note';
selectedProfile.setAttribute('role', 'note');
document.querySelector('.roi-center').prepend(selectedProfile);
const selectedEvidence = document.createElement('section');
document.querySelector('.roi-detail').append(selectedEvidence);
const selectedRender = render;
let evidenceSerial = 0;
const selectedScopeText = () => lang === 'vi'
  ? 'DINOv3-7B · Phát triển MPDD bracket_white 1024×1024. Mã hàng MPDD-WHITE1024-DEV · Mặt trước · Một ROI toàn ảnh. Cần người vận hành xem xét.'
  : 'DINOv3-7B · MPDD bracket_white 1024×1024 개발 검사. 품번 MPDD-WHITE1024-DEV · 정면 · 전체 화면 ROI 1개. 작업자 검토가 필요합니다.';
render = function () {
  selectedRender();
  selectedProfile.textContent = selectedScopeText();
  selectedEvidence.replaceChildren();
  const serial = ++evidenceSerial;
  if (!state?.model_result || dirty) return;
  const target = state;
  fetch(`/api/inspections/${target.inspection.id}/dino-evidence?revision=${target.inspection.revision}`)
    .then(async response => {
      if (!response.ok) throw new Error('evidence_unavailable');
      return response.json();
    }).then(value => {
      if (serial !== evidenceSerial || state !== target || dirty) return;
      const title = document.createElement('h3');
      title.textContent = lang === 'vi' ? 'Căn cứ đánh giá' : '판정 근거';
      const line = document.createElement('p');
      line.textContent = lang === 'vi'
        ? `Điểm ${value.score.toFixed(6)} · Ngưỡng ${value.cutoff.toFixed(6)}. 32 ảnh tham chiếu · 64 ảnh hiệu chuẩn bình thường.`
        : `이상 점수 ${value.score.toFixed(6)} · 기준 ${value.cutoff.toFixed(6)}. 정상 참조 32장 · 정상 보정 64장.`;
      selectedEvidence.append(title, line);
    }).catch(() => { /* Retained evidence remains available in the report. */ });
};
if (!$('partNumber').value) $('partNumber').value = 'MPDD-WHITE1024-DEV';
render();
