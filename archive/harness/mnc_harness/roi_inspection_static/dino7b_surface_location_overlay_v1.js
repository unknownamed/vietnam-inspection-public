// Explicit image-only improvement profile; never draw synthetic defect boxes.
const chWords={ko:{title:'Surface 이미지·위치 검사 · 개발용',scope:'원본2448×2048 전체화면 · GTweight200 · CAL64 · 공개 개발 검사',analyze:'확정 영역 검사',model:'이미지 판정',operator:'작업자 판정',run:'검사 중',confirm:'기준 버전과 검사 영역을 확정하십시오.',scopeError:'Surface 원본2448×2048 전체화면 기준으로 저장·확정하십시오.',reinspect:'검사 영역 변경 · 재검사 필요',ng:'불량 의심',ok:'정상 기준 범위',pending:'검토 대기',reviewOK:'양품',reviewNG:'불량',save:'작업자 판정 저장',report:'검사 보고서',history:'검사 이력',source:'실행 근거',reviewer:'작업자',note:'검토 기록',legend:'파란 점선: 확정 검사 영역 · 빨간 실선: 의심 위치',logit:'판정 점수 / 기준',limit:'공개 개발 프로필 · 현장 성능 미검증',actor:'작업자를 입력하십시오.'},vi:{title:'Kiểm tra ảnh và vị trí Surface · Phát triển',scope:'Ảnh gốc2448×2048 toàn ảnh · GTweight200 · CAL64 · Kiểm tra phát triển công khai',analyze:'Kiểm tra vùng đã xác nhận',model:'Đánh giá ảnh',operator:'Đánh giá của người vận hành',run:'Đang kiểm tra',confirm:'Xác nhận phiên bản mẫu và vùng kiểm tra.',scopeError:'Lưu và xác nhận ảnh Surface gốc2448×2048 với ROI toàn ảnh.',reinspect:'ROI thay đổi · Cần kiểm tra lại',ng:'Nghi ngờ lỗi',ok:'Trong ngưỡng bình thường',pending:'Chờ đánh giá',reviewOK:'Đạt',reviewNG:'Lỗi',save:'Lưu đánh giá của người vận hành',report:'Báo cáo kiểm tra',history:'Lịch sử kiểm tra',source:'Nguồn thực thi',reviewer:'Người vận hành',note:'Ghi chú đánh giá',legend:'Nét đứt xanh: ROI đã xác nhận · Nét đỏ: vị trí nghi ngờ',logit:'Điểm đánh giá / Ngưỡng',limit:'Hồ sơ phát triển công khai · Chưa xác minh hiệu năng tại nhà máy',actor:'Nhập tên người vận hành.'}};
const chT=k=>chWords[lang][k];let chValue=null,chBusy=false,chSerial=0;
document.querySelector('.roi-model').innerHTML='<h3 id="chTitle"></h3><p id="chScope"></p><button id="chAnalyze" class="button primary full"></button><p id="chGate"></p><section id="chResult" hidden><h3 id="chModel"></h3><strong id="chDecision"></strong><p id="chLogit"></p><a id="chSource" target="_blank" rel="noopener"></a></section><section id="chReview" hidden><h3 id="chOperator"></h3><label class="field"><span id="chReviewerTitle"></span><input id="chReviewer" maxlength="100"></label><select id="chReviewDecision"><option value="pending"></option><option value="ok"></option><option value="ng"></option></select><label class="field"><span id="chNoteTitle"></span><textarea id="chReviewNote" maxlength="4000"></textarea></label><button id="chSaveReview" class="button secondary full"></button></section><p><a id="chReport" target="_blank" rel="noopener" hidden></a></p><p id="chLimit"></p><div id="chHistory"></div>';
// Keep source controls for the existing script, hide only unused model output UI.
$('drawDefect').hidden=true;document.querySelector('.legend-defect').hidden=true;
$('findings').closest('section').hidden=true;$('defectLayer').hidden=true;
const chStyle=document.createElement('style');chStyle.textContent='#chResult,#chReview{margin-top:16px;border-top:1px solid #E6E1DE;padding-top:12px}#chHistory a{display:block;margin:5px 0;font-size:11px}.roi-model #chGate:empty{display:none}';document.head.append(chStyle);
function chCAS(){return{expected_revision:state.inspection.revision,expected_roi_version:state.roi.roi_version,expected_review_revision:rrWorkflow.review.review_revision}}
function chScopeOK(){return !!state&&state.inspection.part_number==='SURFACE2448-DEV'&&state.inspection.product_family==='other'&&state.inspection.image_width===2448&&state.inspection.image_height===2048&&state.roi.view==='front'&&regions.length===1&&regions[0].x===0&&regions[0].y===0&&regions[0].width===2448&&regions[0].height===2048}
function chRender(){
 for(const[id,k]of[['chTitle','title'],['chScope','scope'],['chAnalyze',chBusy?'run':'analyze'],['chModel','model'],['chOperator','operator'],['chReviewerTitle','reviewer'],['chNoteTitle','note'],['chSaveReview','save'],['chReport','report'],['chSource','source'],['chLimit','limit']])$(id).textContent=chT(k);
 for(const[o,k]of [...$('chReviewDecision').options].map((o,i)=>[o,['pending','reviewOK','reviewNG'][i]]))o.textContent=chT(k);
 document.querySelector('.legend-roi').textContent=chT('legend');document.querySelector('.roi-note[data-t="note"]').textContent=chT('scope');
 const confirmed=rrCurrent()&&rrWorkflow?.confirmation_current,ready=confirmed&&!dirty&&chScopeOK();$('chAnalyze').disabled=chBusy||!ready;
 $('chGate').textContent=!state?'':dirty?chT('reinspect'):!chScopeOK()?chT('scopeError'):!confirmed?chT('confirm'):chValue?.record&&!chValue.current?chT('reinspect'):'';
 const active=!!chValue?.record&&chValue.current&&!dirty&&confirmed;$('chResult').hidden=$('chReview').hidden=$('chReport').hidden=!active;
 if(active){const a=chValue.record.result.image_assessment;$('chDecision').textContent=chT(a.is_defect?'ng':'ok');$('chLogit').textContent=`${chT('logit')} ${a.logit.toFixed(6)} / ${a.cutoff.toFixed(6)}`;$('chSource').href=`/api/inspections/${state.inspection.id}/surface-location-assessment`;$('chReport').href=`/api/inspections/${state.inspection.id}/report?lang=${lang}`;$('chSaveReview').disabled=chBusy;}
 $('chHistory').querySelectorAll('a').forEach(a=>a.textContent=`${chT('history')} · ${a.dataset.when}`);
}
async function chRefresh(){const id=state?.inspection.id;if(!id)return;const serial=++chSerial;
 const [value,hist]=await Promise.all([api(`/api/inspections/${id}/surface-location-assessment`),api(`/api/inspections/${id}/surface-location-history`)]);
 if(serial!==chSerial||state?.inspection.id!==id)return;chValue=value;$('chHistory').replaceChildren();
 for(const r of hist.items){const a=document.createElement('a');a.href=`/api/inspections/${id}/report?lang=${lang}&assessment_id=${r.assessment_id}`;a.target='_blank';a.rel='noopener';a.dataset.when=r.created_at;$('chHistory').append(a)}
 if(value.operator_review){$('chReviewer').value=value.operator_review.reviewer;$('chReviewDecision').value=value.operator_review.decision;$('chReviewNote').value=value.operator_review.note}chRender();
}
const chBaseRender=render;render=function(){chBaseRender();chRender()};
const chBaseAdopt=adopt;adopt=function(value){chValue=null;chBaseAdopt(value);chRefresh().catch(()=>{});};
$('chAnalyze').onclick=async()=>{if(!state||dirty||chBusy)return;chBusy=true;chRender();try{await api(`/api/inspections/${state.inspection.id}/surface-location-analyze`,{method:'POST',body:JSON.stringify(chCAS())});await chRefresh()}finally{chBusy=false;chRender()}};
$('chSaveReview').onclick=async()=>{if(!state||!chValue?.current||chBusy)return;if(!$('chReviewer').value.trim()){$('message').textContent=chT('actor');return}chBusy=true;chRender();try{await api(`/api/inspections/${state.inspection.id}/surface-location-review`,{method:'POST',body:JSON.stringify({...chCAS(),assessment_id:chValue.record.assessment_id,decision:$('chReviewDecision').value,reviewer:$('chReviewer').value.trim(),note:$('chReviewNote').value.trim()})});await chRefresh()}finally{chBusy=false;chRender()}};
// This profile uses fixed scope; the API still validates every uploaded byte.
$('file').onchange=async()=>{const file=$('file').files[0];if(!file)return;const data=new FormData();data.append('file',file);data.append('part_number','SURFACE2448-DEV');data.append('product_family','other');try{const row=await api('/api/inspections',{method:'POST',body:data});await refresh();await loadInspection(row.id);await rrRefreshWorkflow(row.id)}finally{$('file').value=''}};
chRender();

// The original manual editor owns blue ROI rectangles. Model locations have a
// separate non-interactive layer and never become operator observations.
function surfaceRenderLocationsV1(active){
 const prior=$('surfaceLocationLayerV1');if(prior)prior.remove();
 if(!active)return;
 const layer=node('g',{id:'surfaceLocationLayerV1','pointer-events':'none'});
 for(const item of chValue.record.result.locations){const b=item.bbox;
  layer.append(node('rect',{x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1],fill:'none',stroke:'#bd3636','stroke-width':4}));}
 $('canvas').append(layer);
}
// Run after the appended exact API14 binding and history-language overlays.
queueMicrotask(()=>{const boundRender=chRender;chRender=function(){boundRender();surfaceRenderLocationsV1(chBoundCurrentV14())};chRender()});
