// Appended to the existing ROI module. The model port remains unregistered by default.
Object.assign(words.ko,{runROI:'영역 검사',providerPending:'모델 연결 대기',providerReady:'검사 영역 분석',modelSuspect:'모델 의심 위치',acceptNG:'NG 검토 확정',acceptOK:'OK 검토 확정',holdReview:'판정 보류',report:'보고서',developmentScope:'개발 후보 · 작업자 검토 필요',pilotScope:'등록된 ROI 검증 범위 · 작업자 검토 필요',receiptRequired:'현재 검사 영역의 검증된 분석 결과가 필요합니다.'});
Object.assign(words.vi,{runROI:'Kiểm tra vùng',providerPending:'Chờ kết nối mô hình',providerReady:'Phân tích vùng kiểm tra',modelSuspect:'Vị trí mô hình nghi ngờ',acceptNG:'Xác nhận NG',acceptOK:'Xác nhận OK',holdReview:'Chờ xác minh',report:'Báo cáo',developmentScope:'Ứng viên phát triển · Cần người vận hành xem xét',pilotScope:'Phạm vi ROI đã đăng ký · Cần người vận hành xem xét',receiptRequired:'Cần kết quả đã xác minh cho vùng kiểm tra hiện tại.'});
Object.assign(words.ko,{resultDetail:'위치·실행 출처',nativeBox:'원본 좌표',executionSource:'검증된 실행 기록',detailUnavailable:'현재 기록을 확인할 수 없습니다. 사진을 다시 선택하십시오.',scopeLabel:'적용 범위',modelLabel:'분석 모델',roiZoom:'검사 영역 확대'});
Object.assign(words.vi,{resultDetail:'Vị trí · Nguồn thực thi',nativeBox:'Tọa độ ảnh gốc',executionSource:'Hồ sơ thực thi đã xác minh',detailUnavailable:'Không xác minh được hồ sơ hiện tại. Vui lòng chọn lại ảnh.',scopeLabel:'Phạm vi áp dụng',modelLabel:'Mô hình phân tích',roiZoom:'Phóng to vùng kiểm tra'});
Object.assign(words.ko,{documentTitle:'M&C · 검사 영역',imageOverlayLabel:'검사 이미지와 검사 영역',languageLabel:'언어'});
Object.assign(words.vi,{documentTitle:'M&C · Vùng kiểm tra',imageOverlayLabel:'Ảnh và vùng kiểm tra',languageLabel:'Ngôn ngữ'});
const providerSection=document.querySelector('.roi-model'),analyzeButton=providerSection.querySelector('button');
analyzeButton.removeAttribute('data-t');const providerHeading=providerSection.querySelector('h3'),providerNote=providerSection.querySelector('p');
providerHeading.removeAttribute('data-t');providerNote.removeAttribute('data-t');
// Keep the inspection action next to ROI settings, before manual observations.
providerSection.parentElement.firstElementChild.after(providerSection);
const providerStyle=document.createElement('style');providerStyle.textContent='.roi-model .roi-review-actions{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:9px}.roi-model .roi-review-actions .button{font-size:11px;padding:7px 4px;line-height:1.45;overflow-wrap:anywhere}.roi-model>.button.secondary{margin-top:8px}.roi-model h3{margin-bottom:8px}.roi-model p{margin-bottom:11px}';document.head.append(providerStyle);
const providerControls=document.createElement('div');providerControls.className='roi-preset roi-review-actions';providerSection.append(providerControls);
const decisions=[['ng','acceptNG'],['ok','acceptOK'],['hold','holdReview']].map(([value,key])=>{const b=document.createElement('button');b.className='button secondary';b.onclick=()=>saveROIReview(value);providerControls.append(b);return{b,key}});
const reportButton=document.createElement('button');reportButton.className='button secondary full';providerSection.append(reportButton);
let acceptedModelIDs=new Set(),selectionSnapshot=null,providerBusy=false;
// Pure state helper: review revision changes must preserve rejected findings.
function roiReviewSelection(value,previous){
 const result=value.model_result,rows=result.all_findings||result.findings,valid=new Set(rows.map(r=>r.id));
 const key=[value.inspection.id,result.request_sha256,result.receipt_sha256,result.roi_version,result.model_id].join(':');
 const reviewKey=result.review_persisted?`${key}:review:${value.inspection.revision}`:null;
 const reset=!previous||previous.key!==key||(reviewKey!==null&&previous.reviewKey!==reviewKey);
 const ids=reset?(result.review_persisted?(result.accepted_finding_ids||[]):rows.map(r=>r.id)):previous.ids;
 return{key,reviewKey,ids:ids.filter(id=>valid.has(id))};
}
// End pure review state helper.
async function showROIResultDetail(details,row,target){
 try{const value=await api(`/api/inspections/${target.inspection.id}/roi-execution-record?revision=${target.inspection.revision}`);
  if(!details.isConnected||state?.inspection.id!==target.inspection.id||state.inspection.revision!==value.revision)return;
  const finding=value.findings.find(f=>f.id===row.id),roi=value.regions.find(r=>r.id===finding?.roi_id);if(!finding||!roi)throw new Error('stale_finding');
  const body=document.createElement('div'),box=finding.box,coords=document.createElement('p');coords.textContent=`${t('nativeBox')}: ${box.x}, ${box.y} · ${box.width} × ${box.height} · ROI v${value.roi_version}`;body.append(coords);
  const scope=document.createElement('p');scope.textContent=`${t('modelLabel')}: ${value.model.id} · ${t('scopeLabel')}: ${t(value.use_scope==='development_review'?'developmentScope':'pilotScope')}`;body.append(scope);
  const zoom=node('svg',{viewBox:`${roi.x} ${roi.y} ${roi.width} ${roi.height}`,role:'img','aria-label':t('roiZoom')});zoom.style.cssText='display:block;width:100%;max-height:280px;background:#edf2f5';
  zoom.append(node('image',{href:value.image.url,width:value.image.width,height:value.image.height}));zoom.append(node('rect',{...roi,class:'inspection-roi'}));zoom.append(node('rect',{...box,class:'defect-suspect'}));body.append(zoom);
  const link=document.createElement('a');link.href=value.execution.record_url;link.target='_blank';link.rel='noopener';link.textContent=t('executionSource');body.append(link);details.append(body);details.dataset.loaded='true';
 }catch{const note=document.createElement('p');note.textContent=t('detailUnavailable');details.append(note)}
}
const baseProviderRender=render;
render=function(){baseProviderRender();document.title=t('documentTitle');$('canvas').setAttribute('aria-label',t('imageOverlayLabel'));$('language').setAttribute('aria-label',t('languageLabel'));const result=!dirty&&state?.model_result,ready=!!state?.execution.ready;
 providerHeading.textContent=t(ready?'providerReady':'providerPending');providerNote.textContent=result?t(result.use_scope==='development_review'?'developmentScope':'pilotScope'):t('modelNote');
 analyzeButton.textContent=t('runROI');analyzeButton.disabled=providerBusy||!ready||dirty||!regions.length;
 for(const{b,key}of decisions){b.textContent=t(key);b.disabled=providerBusy||!result}reportButton.textContent=t('report');reportButton.disabled=!result;
 if(!result){selectionSnapshot=null;acceptedModelIDs=new Set();return}
 selectionSnapshot=roiReviewSelection(state,selectionSnapshot);acceptedModelIDs=new Set(selectionSnapshot.ids);const rows=result.all_findings||result.findings;
 if(rows.length&&!observations.length)$('findings').replaceChildren();
 for(const row of rows){const box=row.box,rect=node('rect',{...box,class:'defect-suspect','data-provider-finding':row.id});rect.style.opacity=acceptedModelIDs.has(row.id)?'1':'.25';$('defectLayer').append(rect);
  const wrapper=document.createElement('div');wrapper.className='roi-row';const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.checked=acceptedModelIDs.has(row.id);
  check.onchange=()=>{if(check.checked)acceptedModelIDs.add(row.id);else acceptedModelIDs.delete(row.id);selectionSnapshot.ids=[...acceptedModelIDs];rect.style.opacity=check.checked?'1':'.25'};
  label.append(check,document.createTextNode(' '+t(row.defect_type==='surface_defect_suspected'?'surface':row.defect_type)));
  const small=document.createElement('small');small.textContent=t('modelSuspect');label.append(small);wrapper.append(label);
  const details=document.createElement('details'),summary=document.createElement('summary');summary.textContent=t('resultDetail');details.append(summary);const target=state;
  details.ontoggle=()=>{if(details.open&&!details.dataset.requested){details.dataset.requested='true';showROIResultDetail(details,row,target)}};wrapper.append(details);$('findings').append(wrapper);
 }
};
analyzeButton.onclick=async()=>{if(dirty||!state)return;const target=state;providerBusy=true;render();try{adoptSaved(await api(`/api/inspections/${target.inspection.id}/analyze`,{method:'POST',body:JSON.stringify({expected_revision:target.inspection.revision,expected_roi_version:target.roi.roi_version})}));message('saved')}catch{}finally{providerBusy=false;render()}};
async function saveROIReview(decision){if(!state?.model_result||dirty){message('receiptRequired',true);return}if(!$('reviewer').value.trim()){message('reviewerRequired',true);return}const target=state;providerBusy=true;render();try{adoptSaved(await api(`/api/inspections/${target.inspection.id}/roi-review`,{method:'POST',body:JSON.stringify({expected_revision:target.inspection.revision,expected_roi_version:target.roi.roi_version,reviewer:$('reviewer').value.trim(),decision,accepted_finding_ids:[...acceptedModelIDs],note:$('observation').value.trim()||null})}));message('saved')}catch{}finally{providerBusy=false;render()}}
reportButton.onclick=()=>{if(state?.model_result&&!dirty)window.open(`/api/inspections/${state.inspection.id}/report?lang=${lang}&revision=${state.inspection.revision}`,'_blank','noopener')};
render();
