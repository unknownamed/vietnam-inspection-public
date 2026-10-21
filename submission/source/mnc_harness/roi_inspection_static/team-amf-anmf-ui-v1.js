/* Explicit supplied AMF/ANMF whole-frame route; never automatic aluminum classification. */
const teamWords={ko:{title:'중간 프레임 표면 검사',scope:'AMF / ANMF를 직접 선택하십시오. 원본 전체화면 판정과 표면 의심 영역만 지원합니다.',analyze:'확정 사진 검사',confirm:'품목과 전체 검사 영역을 저장하고 기준 버전을 명시적으로 확정하십시오.',reinspect:'사진·검사 영역 변경 · 다시 확정하고 검사하십시오.',ng:'불량 의심',ok:'정상 기준 범위',report:'검사 보고서',reviewer:'작업자',operator:'작업자 판정',note:'검토 기록',save:'작업자 판정 저장',pending:'검토 대기',reviewOK:'양품',reviewNG:'불량',run:'검사 처리 중',cancel:'검사 취소',cancelled:'검사 취소 요청을 확인했습니다. 실행 정리를 기다립니다.',failed:'요청을 완료하지 못했습니다. 현재 상태와 저장 이력을 확인하십시오.',scopeError:'선택한 품목의 등록된 원본 크기·정면 전체 검사 영역을 확인하십시오.',limit:'표면 의심 영역은 개별 결함 박스·유형·발생 확률을 의미하지 않습니다.'},vi:{title:'Kiểm tra bề mặt khung giữa',scope:'Chọn rõ AMF / ANMF. Chỉ đánh giá toàn ảnh gốc và vùng nghi ngờ bề mặt.',analyze:'Kiểm tra ảnh đã xác nhận',confirm:'Lưu sản phẩm và vùng toàn ảnh; xác nhận rõ phiên bản mẫu.',reinspect:'Ảnh hoặc vùng đã đổi · Xác nhận và kiểm tra lại.',ng:'Nghi ngờ lỗi',ok:'Trong ngưỡng bình thường',report:'Báo cáo kiểm tra',reviewer:'Người vận hành',operator:'Đánh giá của người vận hành',note:'Ghi chú đánh giá',save:'Lưu đánh giá',pending:'Chờ đánh giá',reviewOK:'Đạt',reviewNG:'Lỗi',run:'Đang xử lý kiểm tra',cancel:'Hủy kiểm tra',cancelled:'Đã nhận yêu cầu hủy. Đang chờ thu dọn quá trình.',failed:'Không thể hoàn tất yêu cầu. Kiểm tra trạng thái và lịch sử đã lưu.',scopeError:'Kiểm tra sản phẩm, kích thước ảnh đã đăng ký và vùng toàn ảnh chính diện.',limit:'Vùng nghi ngờ không phải hộp từng lỗi, loại lỗi hoặc xác suất.'}};
const chT=k=>teamWords[lang][k];let chValue=null,chBusy=false,chSerial=0,teamLoading=false,teamToken=null,teamCaptures=null;
document.querySelector('.roi-model').innerHTML='<h3 id="chTitle"></h3><p id="chScope"></p><button id="chAnalyze" class="button primary full"></button><button id="chCancel" class="button secondary full" hidden></button><p id="chGate" role="status"></p><section id="chResult" hidden><h3 id="chModel"></h3><strong id="chDecision"></strong><a id="chSource" target="_blank" rel="noopener" hidden></a></section><section id="chReview" hidden><h3 id="chOperator"></h3><label class="field"><span id="chReviewerTitle"></span><input id="chReviewer" maxlength="100"></label><select id="chReviewDecision"><option value="pending"></option><option value="ok"></option><option value="ng"></option></select><label class="field"><span id="chNoteTitle"></span><textarea id="chReviewNote" maxlength="4000"></textarea></label><button id="chSaveReview" class="button secondary full"></button></section><p><a id="chReport" target="_blank" rel="noopener" hidden></a></p><p id="chLimit"></p><div id="chHistory"></div>';
$('drawDefect').hidden=true;document.querySelector('.legend-defect').hidden=true;$('findings').closest('section').hidden=true;$('defectLayer').hidden=true;
const semantic=document.createElementNS('http://www.w3.org/2000/svg','image');semantic.id='teamSemantic';semantic.style.pointerEvents='none';$('canvas').insertBefore(semantic,$('roiLayer'));
const teamStyle=document.createElement('style');teamStyle.textContent='#chResult,#chReview{margin-top:16px;border-top:1px solid #E6E1DE;padding-top:12px}#chHistory a{display:block;margin:6px 0;min-height:32px}.roi-model button{margin-top:8px}';document.head.append(teamStyle);
function chCAS(){return{expected_revision:state.inspection.revision,expected_roi_version:state.roi.roi_version,expected_review_revision:rrWorkflow.review.review_revision};}
function chScopeOK(){const i=state?.inspection;return !!i&&['AMF','ANMF'].includes(i.part_number)&&state.roi.view==='front'&&regions.length===1&&regions[0].x===0&&regions[0].y===0&&regions[0].width===i.image_width&&regions[0].height===i.image_height&&!!teamCaptures?.[i.part_number]?.some(([w,h])=>w===i.image_width&&h===i.image_height);}
function chBoundCurrentV14(){
 if(!state||dirty||teamLoading||rrBusy||!chScopeOK()||!rrCurrent()||!rrWorkflow?.confirmation_current||!chValue?.current||!chValue.record)return false;
 const r=chValue.record,q=r.request;return r.inspection_id===state.inspection.id&&q.inspection_id===state.inspection.id&&q.inspection_revision===state.inspection.revision&&q.roi_version===state.roi.roi_version&&q.roi_sha256===state.roi.roi_sha256&&JSON.stringify(q)===JSON.stringify(r.reference_binding.request)&&JSON.stringify(r.reference_binding.confirmation)===JSON.stringify(rrWorkflow.review.confirmation);
}
function chRender(){
 const ready=chBoundCurrentV14();
 for(const[id,k]of [['chTitle','title'],['chScope','scope'],['chAnalyze',chBusy?'run':'analyze'],['chCancel','cancel'],['chOperator','operator'],['chReviewerTitle','reviewer'],['chNoteTitle','note'],['chSaveReview','save'],['chReport','report'],['chLimit','limit']])$(id).textContent=chT(k);
 $('chModel').textContent='DINOv2 ViT-S/14 · '+(state?.inspection.part_number||'AMF / ANMF');
 for(const[o,k]of [...$('chReviewDecision').options].map((o,i)=>[o,['pending','reviewOK','reviewNG'][i]]))o.textContent=chT(k);
 $('chAnalyze').disabled=chBusy||teamLoading||!state||dirty||!chScopeOK()||!rrWorkflow?.confirmation_current||!rrCurrent();
 $('chResult').hidden=$('chReview').hidden=$('chReport').hidden=!ready;$('chHistory').hidden=teamLoading||dirty||!state;$('chSaveReview').disabled=chBusy||!ready;$('chCancel').hidden=!teamToken;
 if(ready){const r=chValue.record;$('chDecision').textContent=chT(r.result.image_assessment.is_defect?'ng':'ok');$('chReport').href='/api/inspections/'+state.inspection.id+'/report?lang='+lang+'&assessment_id='+r.assessment_id;
   if(r.result.semantic_positive_pixels>0){semantic.setAttribute('href','/api/inspections/'+state.inspection.id+'/team-semantic-map?assessment_id='+r.assessment_id);semantic.setAttribute('x','0');semantic.setAttribute('y','0');semantic.setAttribute('width',String(state.inspection.image_width));semantic.setAttribute('height',String(state.inspection.image_height));semantic.hidden=false;semantic.style.display='';}else semantic.style.display='none';
 }else{$('chReport').removeAttribute('href');semantic.removeAttribute('href');semantic.style.display='none';}
 $('chGate').textContent=!state?'':dirty?chT('reinspect'):!chScopeOK()?chT('scopeError'):!rrWorkflow?.confirmation_current?chT('confirm'):'';
 window.__editableReportBindingV3?.({photo:state?.inspection.id||null,assessment:chValue?.record?.assessment_id||null,ready:!teamLoading&&!dirty&&!!state,loading:teamLoading,dirty,language:lang});
 const note=document.querySelector('.roi-note[data-t="note"]');if(note)note.textContent=chT('scope');
 const title=$('imageTitle');if(state&&/^(?:[a-f0-9-]{32,64}|\d{6})(?:\.[a-z]+)?$/i.test(state.inspection.filename)){title.textContent=(state.inspection.part_number||'')+' · '+(lang==='vi'?'Ảnh kiểm tra':'검사 사진');title.title=title.textContent;}
}
const teamRender=render;render=function(){teamRender();chRender();};
async function chRefresh(){
 const id=state?.inspection.id;if(!id)return;const serial=++chSerial;
 const[v,h]=await Promise.all([api('/api/inspections/'+id+'/team-image-assessment'),api('/api/inspections/'+id+'/team-image-history')]);
 if(serial!==chSerial||state?.inspection.id!==id)return;chValue=v;$('chHistory').replaceChildren();
 for(const row of h.items){const a=document.createElement('a');a.href='/api/inspections/'+id+'/report?assessment_id='+row.assessment_id+'&lang='+lang;a.target='_blank';a.rel='noopener';a.dataset.when=row.created_at;a.textContent=(lang==='vi'?'Lịch sử kiểm tra':'검사 이력')+' · '+row.created_at;$('chHistory').append(a);}
 const review=v.operator_review;$('chReviewer').value=review?.reviewer||'';$('chReviewDecision').value=review?.decision||'pending';$('chReviewNote').value=review?.note||'';chRender();
}
const teamLoad=loadInspection;loadInspection=async function(id){teamLoading=true;chValue=null;chRender();try{await teamLoad(id);await chRefresh();}finally{teamLoading=false;chRender();}};
async function teamPost(url,value,headers={}){const r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json',...headers},body:JSON.stringify(value)});if(!r.ok)throw Error('request');return r.json();}
$('chAnalyze').onclick=async()=>{
 if($('chAnalyze').disabled)return;chBusy=true;chRender();const id=state.inspection.id,cas=chCAS();
 try{
   const b=await teamPost('/api/product-query/begin',{inspection_id:id,CAS:cas});
   if(b.token){teamToken={token:b.token,inspection_id:b.inspection_id,revision:b.revision,session_id:b.session_id};chRender();await teamPost('/api/inspections/'+id+'/team-image-analyze',cas,{'X-Product-Query-Token':b.token});}
   if(state?.inspection.id===id)await chRefresh();
 }catch{if(state?.inspection.id===id)$('chGate').textContent=chT('failed');}
 finally{
   if(teamToken){try{const status=await teamPost('/api/product-query/status',teamToken);if(status.closure_verified)teamToken=null;}catch{}}
   chBusy=false;chRender();
 }
};
$('chCancel').onclick=async()=>{if(!teamToken)return;try{await teamPost('/api/product-query/cancel',teamToken);$('chGate').textContent=chT('cancelled');}catch{$('chGate').textContent=chT('failed');}};
$('chSaveReview').onclick=async()=>{if(!chBoundCurrentV14())return;try{const v=await teamPost('/api/inspections/'+state.inspection.id+'/team-image-review',{...chCAS(),assessment_id:chValue.record.assessment_id,decision:$('chReviewDecision').value,reviewer:$('chReviewer').value,note:$('chReviewNote').value});chValue=v;chRender();}catch{$('chGate').textContent=chT('failed');}};
function teamNames(){document.querySelectorAll('#worklist .roi-work-row').forEach((b,i)=>{const small=b.querySelector('small');if(!small)return;if(/^(?:[a-f0-9-]{32,64}|\d{6})(?:\.[a-z]+)?$/i.test(small.textContent)){small.hidden=true;small.removeAttribute('title');const label=(lang==='vi'?'Ảnh kiểm tra ':'검사 사진 ')+(i+1);if(b.title!==label)b.title=label;}});}
new MutationObserver(teamNames).observe($('worklist'),{childList:true,subtree:true});
fetch('/api/config').then(r=>{if(!r.ok)throw Error('config');return r.json();}).then(v=>{teamCaptures=v.team_product_profile.capture_profiles;chRender();}).catch(()=>{teamCaptures=null;chRender();});chRender();
