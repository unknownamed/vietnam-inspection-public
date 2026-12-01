// Display/action gate only. The server's receipt replay remains authoritative.
function chCanonicalV14(value){
 if(Array.isArray(value))return '['+value.map(chCanonicalV14).join(',')+']';
 if(value&&typeof value==='object')return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+chCanonicalV14(value[k])).join(',')+'}';
 return JSON.stringify(value);
}
function chBoundCurrentV14(){
 if(!state||dirty||rrBusy||!chScopeOK()||!rrCurrent()||!rrWorkflow?.confirmation_current||!chValue?.current||!chValue.record)return false;
 const record=chValue.record,request=record.request,bound=record.reference_binding,roi=state.roi;
 if(!request||!bound||!rrWorkflow.review.confirmation||record.inspection_id!==state.inspection.id)return false;
 return request.inspection_id===state.inspection.id&&request.inspection_revision===state.inspection.revision&&
  request.roi_version===roi.roi_version&&request.roi_sha256===roi.roi_sha256&&request.view===roi.view&&
  chCanonicalV14(request.image)===chCanonicalV14(roi.image)&&
  chCanonicalV14(request.regions)===chCanonicalV14(roi.regions)&&
  chCanonicalV14(request)===chCanonicalV14(bound.request)&&
  chCanonicalV14(bound.confirmation)===chCanonicalV14(rrWorkflow.review.confirmation);
}
let chDraftIdentityV14=null;
const chBindingBaseRenderV14=chRender;
chRender=function(){
 chBindingBaseRenderV14();
 const active=chBoundCurrentV14(),record=chValue?.record;
 const identity=active?JSON.stringify([state.inspection.id,record.assessment_id]):null;
 if(!active||identity!==chDraftIdentityV14){
  const review=active?chValue.operator_review:null;
  $('chReviewer').value=review?.reviewer||'';
  $('chReviewDecision').value=review?.decision||'pending';
  $('chReviewNote').value=review?.note||'';
  chDraftIdentityV14=identity;
 }
 $('chResult').hidden=$('chReview').hidden=$('chReport').hidden=!active;
 $('chSaveReview').disabled=chBusy||!active;
 if(active){
  const query='assessment_id='+encodeURIComponent(record.assessment_id);
  $('chSource').href=`/api/inspections/${state.inspection.id}/casting-image-assessment?${query}`;
  $('chReport').href=`/api/inspections/${state.inspection.id}/report?lang=${lang}&${query}`;
 }else{
  $('chSource').removeAttribute('href');$('chReport').removeAttribute('href');
  if(record&&state&&!dirty&&rrWorkflow?.confirmation_current)$('chGate').textContent=chT('reinspect');
 }
};
const chBindingBaseSaveV14=$('chSaveReview').onclick;
$('chSaveReview').onclick=function(){if(chBoundCurrentV14())return chBindingBaseSaveV14();};
chRender();
