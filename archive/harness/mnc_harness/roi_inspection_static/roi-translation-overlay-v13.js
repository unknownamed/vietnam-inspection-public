// Explicit proposal only. rrMutation preserves the existing CAS and review gate.
const rtWords={ko:{button:'이동 정합 ROI 제안',scope:'같은 크기 사진의 제한된 이동만 제안합니다. 제안 후 작업자 확정이 필요합니다.'},vi:{button:'Đề xuất ROI theo dịch chuyển',scope:'Chỉ đề xuất dịch chuyển giới hạn giữa ảnh cùng kích thước. Cần người vận hành xác nhận.'}};
const rtButton=document.createElement('button');rtButton.id='rrTranslationV13';rtButton.className='button secondary';rtButton.type='button';
$('rrPropose').insertAdjacentElement('afterend',rtButton);
function rtRender(){
 const words=rtWords[lang]||rtWords.ko;rtButton.textContent=words.button;
 rtButton.disabled=$('rrPropose').disabled;
 rrPanel.querySelector('[data-rr="incomplete"]').textContent=words.scope;
}
const rtBaseRender=render;render=function(){rtBaseRender();rtRender()};
rtButton.onclick=()=>{
 if(rtButton.disabled)return;
 if(dirty){rrNotice('saveFirst',true);return}
 rrMutation('propose-translation-v2').then(value=>{if(value)rrNotice(value.workflow.review.proposal?.alignment_status==='failed'?'manual':'proposal')}).catch(()=>{});
};
rtRender();
