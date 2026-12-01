// Append after the existing manual ROI + provider module, in the same scope.
// Server routes own the reference/version/confirmation contract. This overlay
// never registers a backend or confirms a proposal automatically.
const rrWords={ko:{title:'ROI 기준',choose:'기준 버전 선택',none:'기준을 선택하십시오',apply:'기준 적용 · 제안',settings:'ROI 설정',preview:'기준 사진',customer:'거래처',name:'버전명',source:'기준 사진 출처',use:'허용 사용 범위',actor:'확정 작업자',development:'개발용 기준',newPhoto:'새 기준 사진 등록',loadPhoto:'선택 기준 사진 수정',saveVersion:'새 기준 버전 저장',saveNew:'새 기준으로 등록',photoOnly:'현재 사진에만 저장',confirm:'검사 영역 확정',propose:'ROI 제안',history:'검토 이력',manual:'사진이 다릅니다. 검사 영역을 직접 지정하고 저장한 뒤 확정하십시오.',proposal:'제안 영역을 검토한 뒤 확정하십시오.',confirmed:'검사 영역 확정 완료',required:'기준을 적용하고 검사 영역을 검토·확정하십시오.',reinspect:'검사 영역 변경 · 재검사 필요',fields:'거래처·버전명·출처·허용 범위·작업자를 입력하십시오.',saveFirst:'현재 사진의 변경 영역을 먼저 저장하십시오.',pickFirst:'기준 버전을 먼저 선택하십시오.',drawFirst:'기준 사진에 검사 영역을 지정하십시오.',saved:'새 기준 버전을 저장했습니다. 적용할 버전을 선택하십시오.',scope:'개발 기준 · 현장 승인과 구분 · 작업자 확정 필수',viewMismatch:'촬영면에 맞는 기준을 선택하십시오.',newMode:'새 기준 사진을 등록한 뒤 검사 영역을 지정하십시오.',incomplete:'자동 정합은 아직 제공하지 않습니다. 같은 RGB 픽셀만 그대로 제안합니다.'},vi:{title:'Tham chiếu ROI',choose:'Chọn phiên bản tham chiếu',none:'Chọn tham chiếu',apply:'Áp dụng · Đề xuất',settings:'Cài đặt ROI',preview:'Ảnh tham chiếu',customer:'Khách hàng',name:'Tên phiên bản',source:'Nguồn ảnh tham chiếu',use:'Phạm vi sử dụng cho phép',actor:'Người xác nhận',development:'Tham chiếu phát triển',newPhoto:'Đăng ký ảnh tham chiếu mới',loadPhoto:'Sửa ảnh tham chiếu đã chọn',saveVersion:'Lưu phiên bản tham chiếu mới',saveNew:'Đăng ký tham chiếu mới',photoOnly:'Chỉ lưu cho ảnh hiện tại',confirm:'Xác nhận vùng kiểm tra',propose:'Đề xuất ROI',history:'Lịch sử kiểm tra',manual:'Ảnh khác tham chiếu. Vẽ vùng kiểm tra, lưu và xác nhận thủ công.',proposal:'Kiểm tra vùng đề xuất trước khi xác nhận.',confirmed:'Đã xác nhận vùng kiểm tra',required:'Áp dụng tham chiếu, kiểm tra và xác nhận vùng.',reinspect:'Vùng đã thay đổi · Cần kiểm tra lại',fields:'Nhập khách hàng, tên phiên bản, nguồn, phạm vi sử dụng và người xác nhận.',saveFirst:'Lưu vùng đã sửa cho ảnh hiện tại trước.',pickFirst:'Chọn phiên bản tham chiếu trước.',drawFirst:'Vẽ vùng kiểm tra trên ảnh tham chiếu.',saved:'Đã lưu phiên bản mới. Chọn phiên bản để áp dụng.',scope:'Tham chiếu phát triển · Không phải phê duyệt tại nhà máy · Cần người xác nhận',viewMismatch:'Chọn tham chiếu phù hợp với hướng chụp.',newMode:'Đăng ký ảnh tham chiếu mới, sau đó vẽ vùng kiểm tra.',incomplete:'Chưa có căn chỉnh tự động. Chỉ đề xuất giữ nguyên khi các pixel RGB giống hệt.'}};
const rrText=key=>(rrWords[lang]||rrWords.ko)[key];
const rrPanel=document.createElement('section');rrPanel.className='reference-review-v1';
rrPanel.innerHTML='<h2 data-rr="title"></h2><label class="field"><span data-rr="choose"></span><select id="rrVersion"></select></label><button id="rrApply" class="button primary full" data-rr="apply"></button><p id="rrStatus" class="roi-note" role="status" aria-live="polite"></p><details id="rrSettings"><summary data-rr="settings"></summary><img id="rrPreview" alt="" hidden><p id="rrMetadata" class="roi-note"></p><label class="field"><span data-rr="customer"></span><input id="rrCustomer" maxlength="120"></label><label class="field"><span data-rr="name"></span><input id="rrName" maxlength="160"></label><label class="field"><span data-rr="source"></span><textarea id="rrSource" maxlength="1000" rows="2"></textarea></label><label class="field"><span data-rr="use"></span><textarea id="rrUse" maxlength="1000" rows="2"></textarea></label><label class="field"><span data-rr="actor"></span><input id="rrActor" maxlength="100"></label><label class="rr-checkbox"><input id="rrDevelopment" type="checkbox" checked><span data-rr="development"></span></label><div class="rr-actions"><button id="rrNewPhoto" class="button secondary" data-rr="newPhoto"></button><button id="rrLoadPhoto" class="button secondary" data-rr="loadPhoto"></button><button id="rrSaveVersion" class="button secondary" data-rr="saveVersion"></button><button id="rrSaveNew" class="button secondary" data-rr="saveNew"></button></div></details><div class="rr-actions"><button id="rrPropose" class="button secondary" data-rr="propose"></button><button id="rrConfirm" class="button primary" data-rr="confirm"></button></div><a id="rrHistory" target="_blank" rel="noopener" data-rr="history"></a><p class="roi-note" data-rr="scope"></p><p class="roi-note" data-rr="incomplete"></p>';
document.querySelector('.roi-queue').insertBefore(rrPanel,$('upload'));
const rrStyle=document.createElement('style');rrStyle.textContent='.reference-review-v1{border-bottom:1px solid var(--line);margin-bottom:20px;padding-bottom:18px}.reference-review-v1 h2{font-size:14px;margin-bottom:13px}.reference-review-v1 .field{margin:12px 0}.reference-review-v1 select{max-width:100%;width:100%}.reference-review-v1 summary{cursor:pointer;font-size:12px;font-weight:650;margin:12px 0}.reference-review-v1 textarea{width:100%;box-sizing:border-box}.reference-review-v1 #rrPreview{display:block;width:100%;max-height:150px;object-fit:contain;background:#edf1f4}.reference-review-v1 #rrPreview[hidden]{display:none}.reference-review-v1 .rr-actions{display:grid;grid-template-columns:1fr;gap:7px;margin:12px 0}.reference-review-v1 .button{font-size:11px;white-space:normal;line-height:1.5;padding:8px}.reference-review-v1 .rr-checkbox{display:flex;align-items:center;gap:7px;font-size:11px}.reference-review-v1 #rrHistory{font-size:11px}';document.head.append(rrStyle);
let rrReferences=[],rrWorkflow=null,rrBusy=false,rrLoadSerial=0,rrNewSource=false,rrChoiceRevision=0;
const rrKey=r=>r.reference_id+':'+r.version;
const rrSelected=()=>rrReferences.find(r=>rrKey(r)===$('rrVersion').value);
const rrActor=()=>$('rrActor').value.trim()||$('reviewer').value.trim();
function rrNotice(key,error=false){$('message').textContent=rrText(key);$('message').classList.toggle('error',error)}
function rrCurrent(){return !!state&&rrWorkflow?.review.inspection_id===state.inspection.id&&rrWorkflow.roi.roi_version===state.roi.roi_version&&rrWorkflow.roi.roi_sha256===state.roi.roi_sha256}
function rrFormFromReference(ref){
 if(!ref){$('rrPreview').hidden=true;$('rrPreview').removeAttribute('src');$('rrMetadata').textContent='';return}$('rrCustomer').value=ref.scope.customer;$('rrName').value=ref.name;$('rrSource').value=ref.photo_provenance.source;$('rrUse').value=ref.photo_provenance.permitted_use;$('rrDevelopment').checked=ref.photo_provenance.development_reference;
 $('rrPreview').src=`/api/roi-references/${ref.reference_id}/${ref.version}/photo`;$('rrPreview').hidden=false;
 $('rrMetadata').textContent=`${ref.scope.customer} · ${ref.scope.product} · ${ref.scope.view} · v${ref.version} · ${ref.photo.width} × ${ref.photo.height} · ${ref.created_at}`;
}
function rrRender(){
 rrPanel.querySelectorAll('[data-rr]').forEach(e=>e.textContent=rrText(e.dataset.rr));$('rrPreview').alt=rrText('preview');
 if($('rrVersion').options.length)$('rrVersion').options[0].textContent=rrText('none');
 const current=rrCurrent(),selected=rrSelected(),chosenMatches=current&&selected&&rrWorkflow.review.reference&&rrKey(selected)===rrKey(rrWorkflow.review.reference),confirmed=chosenMatches&&rrWorkflow.confirmation_current;
 $('rrApply').disabled=rrBusy||!state||!selected||dirty;
 $('rrPropose').disabled=rrBusy||!chosenMatches||dirty;
 $('rrConfirm').disabled=rrBusy||!chosenMatches||dirty||!regions.length||confirmed;
 $('rrLoadPhoto').disabled=rrBusy||!selected||dirty;$('rrNewPhoto').disabled=rrBusy||dirty;
 $('rrSaveVersion').disabled=rrBusy||!state||!selected||!regions.length;
 $('rrSaveNew').disabled=rrBusy||!state||!regions.length;
 $('rrVersion').disabled=rrBusy;
 $('rrHistory').hidden=!state;if(state)$('rrHistory').href=`/api/inspections/${state.inspection.id}/roi-reference-review/history`;
 const pending=current&&rrWorkflow.review.proposal?.alignment_status==='failed'&&!rrWorkflow.review.manually_resolved;
 $('rrStatus').textContent=rrText(dirty?'saveFirst':!chosenMatches?'required':pending?'manual':rrWorkflow.reinspection_required&&!state?.model_result?'reinspect':confirmed?'confirmed':rrWorkflow.roi.regions.length?'proposal':'required');
 if(current&&rrWorkflow.review.reference){$('saveROI').removeAttribute('data-t');$('saveROI').textContent=rrText('photoOnly')}
 else{$('saveROI').dataset.t='save';$('saveROI').textContent=t('save')}
 // The server checks the same gate before reserving an execution owner.
 const actionButton=document.querySelector('.roi-model>button');if(actionButton&&(!confirmed||dirty||rrBusy))actionButton.disabled=true;
}
const rrBaseRender=render;render=function(){rrBaseRender();rrRender()};
async function rrRefreshReferences(preferred){
 const response=await api('/api/roi-references?limit=200'),prior=preferred||$('rrVersion').value;
 rrReferences=response.items;$('rrVersion').replaceChildren();
 const none=document.createElement('option');none.value='';none.textContent=rrText('none');$('rrVersion').append(none);
 for(const ref of rrReferences){const option=document.createElement('option');option.value=rrKey(ref);option.textContent=`${ref.scope.customer} · ${ref.scope.product} · ${ref.scope.view} · ${ref.name} v${ref.version}`;$('rrVersion').append(option)}
 $('rrVersion').value=rrReferences.some(r=>rrKey(r)===prior)?prior:'';rrFormFromReference(rrSelected());render();
}
async function rrRefreshWorkflow(id){
 const serial=++rrLoadSerial,choice=rrChoiceRevision,value=await api(`/api/inspections/${id}/roi-reference-review`);
 if(serial!==rrLoadSerial||state?.inspection.id!==id)return;
 rrWorkflow=value.workflow;
 if(!dirty&&value.inspection_state.inspection.revision>=state.inspection.revision)adoptSaved(value.inspection_state);
 const selected=rrWorkflow.review.reference;
 if(selected&&choice===rrChoiceRevision){$('rrVersion').value=rrKey(selected);rrFormFromReference(rrSelected())}
 render();return value;
}
const rrBaseAdopt=adopt;adopt=function(value){rrBaseAdopt(value);if(!rrCurrent()||rrWorkflow.inspection_revision!==value.inspection.revision)rrRefreshWorkflow(value.inspection.id).catch(()=>{});else render()};
function rrCAS(value,target){return{expected_revision:target.inspection.revision,expected_roi_version:target.roi.roi_version,expected_review_revision:value.workflow.review.review_revision,actor:rrActor()}}
function rrAccept(value,target){if(state?.inspection.id!==target.inspection.id)return;rrWorkflow=value.workflow;adoptSaved(value.inspection_state);render()}
async function rrMutation(name,extra={},method='POST'){
 if(!state||!rrActor()){rrNotice('fields',true);return}
 const target=state;rrBusy=true;render();
 try{const current=await api(`/api/inspections/${target.inspection.id}/roi-reference-review`);
  const value=await api(`/api/inspections/${target.inspection.id}/roi-reference-review/${name}`,{method,body:JSON.stringify({...rrCAS(current,target),...extra})});
  rrAccept(value,target);return value;
 }finally{rrBusy=false;render()}
}
async function rrApply(propose=true){
 const selected=rrSelected();if(!selected){rrNotice('pickFirst',true);return}if(dirty){rrNotice('saveFirst',true);return}
 const value=await rrMutation('select',{reference_id:selected.reference_id,version:selected.version});
 if(value&&propose){await rrMutation('propose');rrNotice(rrWorkflow?.review.proposal?.alignment_status==='failed'?'manual':'proposal')}
}
$('rrVersion').onchange=()=>{rrChoiceRevision++;rrFormFromReference(rrSelected());render()};
$('rrApply').onclick=()=>rrApply().catch(()=>{});
$('rrPropose').onclick=()=>{if(dirty){rrNotice('saveFirst',true);return}rrMutation('propose').then(value=>{if(value)rrNotice(value.workflow.review.proposal?.alignment_status==='failed'?'manual':'proposal')}).catch(()=>{})};
$('rrConfirm').onclick=()=>{if(dirty){rrNotice('saveFirst',true);return}rrMutation('confirm').then(value=>{if(value)rrNotice('confirmed')}).catch(()=>{})};
const rrBaseSaveROI=$('saveROI').onclick;
$('saveROI').onclick=()=>{
 if(!rrCurrent()||!rrWorkflow.review.reference){rrBaseSaveROI();return}
 if($('view').value!==state.roi.view){rrNotice('viewMismatch',true);return}
 rrMutation('edit',{regions:structuredClone(regions)},'PUT').catch(()=>{});
};
async function rrSaveReference(asNew){
 if(!state||!regions.length){rrNotice('drawFirst',true);return}
 const selected=rrSelected(),actor=rrActor(),customer=$('rrCustomer').value.trim(),name=$('rrName').value.trim(),source=$('rrSource').value.trim(),use=$('rrUse').value.trim();
 if(!actor||!customer||!name||!source||!use){rrNotice('fields',true);return}
 if(!asNew&&!selected){rrNotice('pickFirst',true);return}
 const target=state,body={source_inspection_id:target.inspection.id,expected_source_revision:target.inspection.revision,
  scope:{customer,product:target.inspection.part_number||target.inspection.product_family,view:$('view').value},regions:structuredClone(regions),
  provenance:{source,permitted_use:use,development_reference:$('rrDevelopment').checked},name,actor};
 if(!asNew){body.reference_id=selected.reference_id;body.parent_version=selected.version;body.expected_latest_version=Math.max(...rrReferences.filter(r=>r.reference_id===selected.reference_id).map(r=>r.version))}
 rrBusy=true;render();try{const value=await api('/api/roi-references',{method:'POST',body:JSON.stringify(body)});await rrRefreshReferences(rrKey(value));rrNotice('saved')}finally{rrBusy=false;render()}
}
$('rrSaveVersion').onclick=()=>rrSaveReference(false).catch(()=>{});$('rrSaveNew').onclick=()=>rrSaveReference(true).catch(()=>{});
// A fresh reference photo follows the existing canonical upload path. Drawing
// and saving it are explicit; opening the picker does not change any reference.
$('rrNewPhoto').onclick=()=>{if(dirty){rrNotice('saveFirst',true);return}rrNewSource=true;$('rrSettings').open=true;$('upload').click();rrNotice('newMode')};
const rrBaseUpload=$('file').onchange;$('file').onchange=async()=>{
 const wasReference=rrNewSource;rrNewSource=false;
 try{await rrBaseUpload();if(state){await rrRefreshWorkflow(state.inspection.id);if(wasReference){$('rrSettings').open=true;rrNotice('newMode')}}}catch{message('error',true)}
};
async function rrLoadReferencePhoto(){
 const selected=rrSelected();if(!selected)return;if(dirty){rrNotice('saveFirst',true);return}
 let createdID=null;rrBusy=true;render();try{
  const response=await fetch(`/api/roi-references/${selected.reference_id}/${selected.version}/photo`);if(!response.ok)throw new Error('retained_reference_photo_unavailable');
  const data=new FormData();data.append('file',await response.blob(),'reference.png');data.append('part_number',selected.scope.product);data.append('product_family',selected.product_family);
  const created=await api('/api/inspections',{method:'POST',body:data});createdID=created.id;await refresh();await loadInspection(created.id);await rrRefreshWorkflow(created.id);
  $('rrVersion').value=rrKey(selected);rrFormFromReference(selected);$('rrSettings').open=true;
 }finally{rrBusy=false;render()}
 // Identity proposal still needs the operator's explicit confirmation.
 if(state?.inspection.id===createdID)await rrApply();
}
$('rrLoadPhoto').onclick=()=>rrLoadReferencePhoto().catch(()=>message('error',true));
rrRefreshReferences().catch(()=>{});render();
