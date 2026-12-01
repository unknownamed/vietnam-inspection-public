/* Optional bundle screen. Existing whole-image query/cancel routes are untouched. */
(()=>{'use strict';
const $=id=>document.getElementById(id),main=document.querySelector('main[data-photo]'),photoID=main.dataset.photo;
const base='/api/operator-multi-roi/'+photoID,imageURL='/api/inspections/'+photoID+'/image';
const lex={ko:{title:'검사 부위 검토',coverage:'전체사진 분석의 위치를 부위별로 표시합니다.',add:'영역 그리기',remove:'선택 삭제',save:'영역 묶음 저장',confirm:'묶음 명시 확정',actor:'확정 작업자',sourceApp:'전체사진 검사 화면',map:'저장 원 분석 연결',report:'부위 보고서',saveReport:'의견 새 차수 저장',print:'인쇄 / PDF',name:'선택 부위 이름',detail:'선택 부위 확대',fresh:'원 분석 목록 새로고침',past:'과거 차수 · 현재 검사 아님',current:'현재 차수',draft:'수정 중 · 저장하고 다시 확정하세요.',saved:'저장됨 · 두 부위 이상과 원 기준을 확인해 명시 확정하세요.',confirmed:'확정됨 · 같은 원사진·기준의 저장 분석을 선택하세요.',mapped:'부위별 위치 표시를 저장했습니다.',error:'입력·차수·원 기준 확정을 확인하고 새로고침하세요. 자동 재시도하지 않습니다.',region:'부위',locations:'검출 위치 수',semantic:'표시 영역(픽셀)',outside:'전체 위치도에 원 분석을 함께 표시합니다.',original:'원 분석 연결',operator:'작업자 작성 · 자동 분석 아님',observations:'관찰',cause_review:'원인 검토',actions:'조치',responsible:'담당',remarks:'비고',bundleHistory:'저장 ROI 차수',reportHistory:'보고서 차수',unsavedReport:'의견을 새 차수로 저장한 뒤 인쇄하세요.'},
vi:{title:'Duyệt các vị trí kiểm tra',coverage:'Hiển thị vị trí từ phân tích toàn ảnh theo từng vùng.',add:'Vẽ vùng',remove:'Xóa vùng chọn',save:'Lưu nhóm vùng',confirm:'Xác nhận nhóm vùng',actor:'Người xác nhận',sourceApp:'Màn hình kiểm tra toàn ảnh',map:'Liên kết phân tích gốc đã lưu',report:'Báo cáo theo vùng',saveReport:'Lưu phiên bản ý kiến mới',print:'In / PDF',name:'Tên vùng chọn',detail:'Phóng to vùng chọn',fresh:'Làm mới danh sách phân tích',past:'Phiên bản cũ · không phải kiểm tra hiện tại',current:'Phiên bản hiện tại',draft:'Đang sửa · lưu và xác nhận lại.',saved:'Đã lưu · xác nhận ít nhất hai vùng và tham chiếu gốc.',confirmed:'Đã xác nhận · chọn phân tích cùng ảnh/tham chiếu.',mapped:'Đã lưu hiển thị vị trí theo vùng.',error:'Kiểm tra đầu vào, phiên bản và xác nhận tham chiếu; làm mới. Không tự thử lại.',region:'Vùng',locations:'Số vị trí hiển thị',semantic:'Vùng hiển thị (pixel)',outside:'Hiển thị phân tích gốc trên sơ đồ toàn ảnh.',original:'Liên kết phân tích gốc',operator:'Người vận hành viết · không phải mô hình',observations:'Quan sát',cause_review:'Xem xét nguyên nhân',actions:'Hành động',responsible:'Phụ trách',remarks:'Ghi chú',bundleHistory:'Phiên bản nhóm ROI',reportHistory:'Phiên bản báo cáo',unsavedReport:'Lưu ý kiến thành phiên bản mới trước khi in.'}};
const tr=k=>lex[$('lang').value][k],ns='http://www.w3.org/2000/svg';
let reuseSource=null,reuseUnknown=false,reusePending=null,reuseEpoch=0,namedParent=null,baselinePending=null,baselineUnknown=false;
let state=null,regions=[],selected=null,dirty=false,busy=false,historical=false,report=null,notes={},reportDirty=false,messageCode='saved',viewedVersion=null;
const listeners=[];const current=()=>regions.find(r=>r.id===selected),size=()=>state?[state.context.image.width,state.context.image.height]:[1,1];
function svg(name,attrs={}){const e=document.createElementNS(ns,name);for(const[k,v]of Object.entries(attrs))e.setAttribute(k,String(v));return e;}
function box(r){return[r.x,r.y,r.x+r.width,r.y+r.height];}
function notify(code){messageCode=code;$('message').textContent=tr(code);}
function invalidate(){dirty=true;report=null;reportDirty=false;$('reportPanel').hidden=true;notify('draft');for(const id of ['confirm','map','report'])$(id).disabled=true;$('save').disabled=busy||historical;}
const overview=$('overlay').parentNode,viewer=document.createElement('div');overview.parentNode.insertBefore(viewer,overview);viewer.append(overview);
const shapes=svg('g');$('overlay').append(shapes);
const pointer=productOperatorROI({svg:$('overlay'),stage:overview,viewer,language:()=>$('lang').value,size,ready:()=>!!state,locked:()=>busy||historical||reuseUnknown,fullframe:false,
 box:()=>current()?box(current()):null,
 set:(b,fresh)=>{if(historical||reuseUnknown)return;if(fresh||!current()){if(regions.length>=32)return;const r={id:crypto.randomUUID(),label:tr('region')+' '+(regions.length+1),x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]};regions.push(r);selected=r.id;}else Object.assign(current(),{x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]});invalidate();render();},
 remove:()=>{if(historical||!current())return;regions=regions.filter(r=>r.id!==selected);selected=regions[0]?.id||null;invalidate();render();},
 selectAt:p=>{const r=[...regions].reverse().find(r=>p[0]>=r.x&&p[0]<=r.x+r.width&&p[1]>=r.y&&p[1]<=r.y+r.height);if(!r)return false;selected=r.id;render();return true;},repaint:()=>render(),subscribe:f=>listeners.push(f)});
async function api(path='',method='GET',body){const response=await fetch(base+path,{method,headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined,cache:'no-store'});const data=await response.json();if(!response.ok)throw Error('bundle_request_failed');return data;}
async function act(fn){if(busy||reuseUnknown)return;busy=true;render();try{await fn();}catch(_){notify('error');}finally{busy=false;render();}}
function apply(value){reuseSource=null;reuseUnknown=false;reusePending=null;reuseEpoch++;state=value;viewedVersion=value.bundle?.revision??null;regions=structuredClone(value.bundle?.regions||[]);selected=regions.some(r=>r.id===selected)?selected:regions[0]?.id||null;dirty=false;historical=false;report=null;reportDirty=false;$('reportPanel').hidden=true;notify(value.current_mapping?'mapped':value.confirmation_current?'confirmed':'saved');render();}
async function loadSources(){const value=await api('/sources');$('source').replaceChildren();for(const row of value.items){const o=document.createElement('option');o.value=row.analysis_id;o.textContent=row.created_at;$('source').append(o);}}
function closeup(region,mapping){const root=svg('svg',{viewBox:[region.x,region.y,region.width,region.height].join(' '),role:'img','aria-label':tr('detail')});root.append(svg('image',{href:imageURL,x:0,y:0,width:size()[0],height:size()[1]}));if(mapping?.source_kind==='semantic_mask')root.append(svg('image',{href:base+'/semantic/'+mapping.source_analysis_id,x:0,y:0,width:size()[0],height:size()[1]}));for(const f of mapping?.findings||[])if(f.native_bbox)root.append(svg('rect',{x:f.native_bbox[0],y:f.native_bbox[1],width:f.native_bbox[2]-f.native_bbox[0],height:f.native_bbox[3]-f.native_bbox[1],class:'source-location'}));return root;}
// Coordinate existing disabled/input signals; no request or saved binding is changed.
const workflowFieldLocks=new Map();let workflowPublished=null;
function coordinateWorkflowControls(){
 const locked=busy||reuseUnknown||baselineUnknown||dirty;
 for(const field of $('reportNotes').querySelectorAll('textarea')){
  if(locked){if(!workflowFieldLocks.has(field))workflowFieldLocks.set(field,field.disabled);field.disabled=true;}
 }
 for(const[field,wasDisabled]of workflowFieldLocks){
  if(!field.isConnected){workflowFieldLocks.delete(field);continue;}
  if(!locked){field.disabled=wasDisabled;workflowFieldLocks.delete(field);}
 }
 if(locked){$('saveReport').disabled=true;$('print').disabled=true;}
 if(dirty)$('reportPanel').hidden=true; // Current draft never presents the old report as current.
 if(baselineUnknown)$('confirm').disabled=true;
 const publication=[busy,reuseUnknown,baselineUnknown,dirty].join('|');
 if(publication!==workflowPublished){workflowPublished=publication;$('confirm').dispatchEvent(new Event('input'));}
}
function render(){
 for(const id of ['title','coverage','add','remove','save','confirm','sourceApp','map','report','saveReport','print'])$(id).textContent=tr(id);
 $('actor').placeholder=tr('actor');$('actor').setAttribute('aria-label',tr('actor'));$('regionName').setAttribute('aria-label',tr('name'));if($('nameLabel').firstChild.nodeType!==3)$('nameLabel').insertBefore(document.createTextNode(''),$('nameLabel').firstChild);$('nameLabel').firstChild.textContent=tr('name')+' ';
 $('widthLabel').firstChild.textContent=$('lang').value==='ko'?'폭(px)':'Rộng(px)';$('heightLabel').firstChild.textContent=$('lang').value==='ko'?'높이(px)':'Cao(px)';$('message').textContent=tr(messageCode);
 document.documentElement.lang=$('lang').value;$('freshSources').textContent=tr('fresh');$('bundleVersions').setAttribute('aria-label',tr('bundleHistory'));
 const [w,h]=size();$('photo').src=imageURL;$('overlay').setAttribute('viewBox',`0 0 ${w} ${h}`);shapes.replaceChildren();
 const mapping=!dirty&&!historical?state?.current_mapping:null;
 for(const f of mapping?.findings||[])if(f.native_bbox)shapes.append(svg('rect',{x:f.native_bbox[0],y:f.native_bbox[1],width:f.native_bbox[2]-f.native_bbox[0],height:f.native_bbox[3]-f.native_bbox[1],class:'source-location'}));
 if(mapping?.source_kind==='semantic_mask')shapes.append(svg('image',{href:base+'/semantic/'+mapping.source_analysis_id,x:0,y:0,width:w,height:h}));
 $('regions').replaceChildren();regions.forEach((r,index)=>{const rect=svg('rect',{x:r.x,y:r.y,width:r.width,height:r.height,class:r.id===selected?'region selected':'region'}),label=svg('text',{x:r.x+4,y:r.y+22,'font-size':22});label.textContent=String(index+1);shapes.append(rect,label);const li=document.createElement('li'),button=document.createElement('button');button.textContent=`${index+1}. ${r.label}`;button.onclick=()=>{selected=r.id;render();};li.append(button);$('regions').append(li);});
 const r=current();for(const[k,v]of Object.entries({x:r?.x,y:r?.y,w:r?.width,h:r?.height})){$(k).value=v??'';$(k).disabled=!r||busy||historical;}
 $('regionName').value=r?.label||'';$('regionName').disabled=!r||busy||historical;$('detail').replaceChildren();if(r)$('detail').append(closeup(r,mapping));
 $('add').disabled=busy||historical||regions.length>=32;$('remove').disabled=busy||historical||!r;$('save').disabled=busy||historical||!dirty;$('confirm').disabled=busy||historical||dirty||regions.length<2||!state?.context.original_request_sha256;$('map').disabled=busy||historical||dirty||!state?.confirmation_current||!$('source').value;$('report').disabled=busy||!$('history').value||dirty;
 for(const f of listeners)f();
 reuseDraw();
 if(reuseUnknown)for(const id of ['add','remove','save','confirm','map','report','x','y','w','h','regionName'])$(id).disabled=true;
 if(report)renderReport();
 coordinateWorkflowControls();
}
function histories(){
 const selectedMapping=$('history').value;$('history').replaceChildren();for(const row of state.mapping_history){const o=document.createElement('option');o.value=row.mapping_id;o.textContent=`ROI v${row.bundle_revision} · ${tr(row.current?'current':'past')}`;$('history').append(o);}if(state.mapping_history.some(x=>x.mapping_id===selectedMapping))$('history').value=selectedMapping;
 $('bundleVersions').replaceChildren();for(const row of state.bundle_history){const o=document.createElement('option');o.value=String(row.revision);o.textContent=`ROI v${row.revision} · ${row.region_count}`;$('bundleVersions').append(o);}if(viewedVersion!==null)$('bundleVersions').value=String(viewedVersion);
}
function observation(row){return row.processing_status==='semantic_observation_not_region_verdict'?tr('semantic')+': '+row.finding_refs[0].semantic_positive_pixels:tr('locations')+': '+row.finding_refs.length;}
function captureNotes(){if(!report)return;for(const field of $('reportNotes').querySelectorAll('textarea')){notes[field.dataset.region]??={};notes[field.dataset.region][field.dataset.field]=field.value;}}
function renderReport(){
 $('reportPanel').hidden=false;$('reportTitle').textContent=tr('report');$('reportScope').textContent=`${tr(report.current?'current':'past')} · ROI v${report.mapping.bundle_revision} · R${report.operator_report.revision} · ${tr('coverage')} ${tr('outside')}`;
 let original=document.getElementById('reportSource');if(!original){original=document.createElement('a');original.id='reportSource';$('reportScope').after(original);}original.textContent=$('lang').value==='ko'?'원 분석 근거':'Căn cứ phân tích gốc';original.href='/api/inspections/'+photoID+'/report?assessment_id='+encodeURIComponent(report.mapping.source_analysis_id)+'&lang='+$('lang').value;original.target='_blank';original.rel='noopener';
 $('reportRows').replaceChildren();$('reportNotes').replaceChildren();
 for(const row of report.mapping.regions){const trr=document.createElement('tr');for(const text of [`${row.number}. ${row.name}`,observation(row)]){const td=document.createElement('td');td.textContent=text;trr.append(td);}const td=document.createElement('td'),b=row.native_bbox;td.append(closeup({x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]},report.mapping));trr.append(td);$('reportRows').append(trr);
  const section=document.createElement('section'),h=document.createElement('h3');h.textContent=`${row.number}. ${row.name} · ${tr('operator')}`;section.append(h);
  const printable=document.createElement('section');printable.className='print-notes';let filled=false;
  for(const field of ['observations','cause_review','actions','responsible','remarks']){const label=document.createElement('label'),input=document.createElement('textarea');label.textContent=tr(field);input.value=notes[row.region_id]?.[field]||'';input.maxLength=4000;input.dataset.region=row.region_id;input.dataset.field=field;input.oninput=()=>{reportDirty=true;captureNotes();$('saveReport').disabled=busy||!!oldReport;$('print').disabled=true;};label.append(input);section.append(label);const savedText=report.operator_report.regions[row.region_id]?.[field]||'';if(savedText.trim()){if(!filled){const heading=document.createElement('h3');heading.textContent=h.textContent;printable.append(heading);filled=true;}const p=document.createElement('p');p.textContent=tr(field)+': '+savedText;printable.append(p);}} $('reportNotes').append(section);if(filled)$('reportNotes').append(printable);
 }
 const oldReport=report.operator_report_history.length&&report.operator_report.revision!==report.operator_report_history[0];for(const input of $('reportNotes').querySelectorAll('textarea'))input.disabled=!!oldReport||busy;
 $('saveReport').disabled=busy||!reportDirty||!!oldReport;$('print').disabled=busy||reportDirty;
 let overview=$('reportOverview');if(!overview){overview=document.createElement('div');overview.id='reportOverview';$('reportScope').after(overview);}overview.replaceChildren();const full=svg('svg',{viewBox:`0 0 ${size()[0]} ${size()[1]}`});full.append(svg('image',{href:imageURL,x:0,y:0,width:size()[0],height:size()[1]}));if(report.mapping.source_kind==='semantic_mask')full.append(svg('image',{href:base+'/semantic/'+report.mapping.source_analysis_id,x:0,y:0,width:size()[0],height:size()[1]}));for(const f of report.mapping.findings)if(f.native_bbox)full.append(svg('rect',{x:f.native_bbox[0],y:f.native_bbox[1],width:f.native_bbox[2]-f.native_bbox[0],height:f.native_bbox[3]-f.native_bbox[1],class:'source-location'}));for(const row of report.mapping.regions){const b=row.native_bbox;full.append(svg('rect',{x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1],class:'region'}));const label=svg('text',{x:b[0]+4,y:b[1]+22,'font-size':22});label.textContent=String(row.number);full.append(label);}overview.append(full);
 let versions=$('reportVersions');if(!versions){versions=document.createElement('select');versions.id='reportVersions';versions.onchange=()=>act(async()=>{if(reportDirty){versions.value=String(report.operator_report.revision);return;}report=await api('/report/'+report.mapping.mapping_id+'?report_revision='+versions.value);notes=structuredClone(report.operator_report.regions);});$('reportScope').after(versions);}versions.setAttribute('aria-label',tr('reportHistory'));versions.replaceChildren();for(const revision of report.operator_report_history){const o=document.createElement('option');o.value=String(revision);o.textContent='R'+revision;versions.append(o);}versions.value=String(report.operator_report.revision);
}

// REUSE_GEOMETRY_V1_BEGIN: optional exact-local metadata layer; no model calls.
const reuseURL='/api/operator-roi-reuse-v1/'+photoID;
const reusePanel=document.createElement('section');reusePanel.id='reuseGeometryV1';
const reuseTitle=document.createElement('h2'),reuseNote=document.createElement('p'),reuseList=document.createElement('select');
const reuseLoad=document.createElement('button'),reuseApply=document.createElement('button'),reuseRecover=document.createElement('button'),reuseDiscard=document.createElement('button');
const reusePreview=document.createElement('img'),reuseStatus=document.createElement('p');
for(const button of [reuseLoad,reuseApply,reuseRecover,reuseDiscard])button.type='button';
reusePreview.alt='';reusePreview.hidden=true;reusePreview.style.maxWidth='320px';reuseStatus.setAttribute('role','status');
reusePanel.append(reuseTitle,reuseNote,reuseLoad,reuseList,reuseApply,reuseRecover,reuseDiscard,reusePreview,reuseStatus);
main.querySelector('nav').after(reusePanel);
const reuseStyle=document.createElement('style');reuseStyle.textContent='#reuseGeometryV1{padding:16px;border:1px solid #CEC6C1;margin:16px 0}#reuseGeometryV1 button,#reuseGeometryV1 select{min-height:46px;margin:4px;padding:10px}@media print{#reuseGeometryV1{display:none}}';document.head.append(reuseStyle);
let reuseOptions=[],reuseMessage='';
const reuseWords={ko:{title:'이전 ROI 불러오기',note:'같은 거래처·품목·촬영면의 최근 저장 영역을 선택하세요. 같은 사진 크기도 정합을 보장하지 않습니다. 현재 사진에서 위치·배율을 검토하고 조정·저장한 뒤 별도로 확정하세요.',load:'저장 영역 조회',apply:'선택한 ROI를 현재 초안으로 불러오기',recover:'저장 결과 읽기 확인',discard:'현재 저장본 읽고 이 초안 취소',save:'현재 사진에만 적용',named_reference:'저장 부위 기준',reference:'원 사진 기준',bundle:'이전 검사',regions:'부위',loaded:'현재 사진의 미확정 초안입니다. 필요하면 조정한 뒤 현재 사진에만 저장하세요. 이전 사진의 확정·판정·의견은 복사하지 않습니다.',unknown:'저장 결과 확인이 필요합니다. 초안은 보존됩니다. 같은 저장을 반복하지 말고 읽기 확인을 누르세요.',error:'품목·촬영면·기준과 최신 차수를 확인하세요. 영역은 자동 정렬하거나 확대·축소하지 않습니다.',recent:'최근 저장 목록입니다. 해당 범위에 맞는 여러 부위가 없으면 새로 그리세요.'},
vi:{title:'Tải lại vùng kiểm tra đã lưu',note:'Chọn vùng đã lưu gần đây cho cùng khách hàng, sản phẩm và mặt chụp. Cùng kích thước ảnh không bảo đảm căn chỉnh. Kiểm tra vị trí/tỷ lệ trên ảnh hiện tại, điều chỉnh và lưu rồi xác nhận riêng.',load:'Đọc danh sách vùng đã lưu',apply:'Tải vùng đã chọn vào bản nháp ảnh hiện tại',recover:'Đọc để xác minh kết quả lưu',discard:'Đọc bản đang lưu và bỏ bản nháp này',save:'Chỉ áp dụng cho ảnh hiện tại',named_reference:'Tham chiếu vùng đã lưu',reference:'Tham chiếu ảnh gốc',bundle:'Kiểm tra trước',regions:'vùng',loaded:'Đây là bản nháp chưa xác nhận của ảnh hiện tại. Điều chỉnh nếu cần và chỉ lưu cho ảnh này. Không sao chép xác nhận, đánh giá hoặc ý kiến của ảnh trước.',unknown:'Chưa xác định kết quả lưu. Bản nháp được giữ lại. Không lặp thao tác lưu; hãy đọc để xác minh.',error:'Kiểm tra sản phẩm, mặt chụp, tham chiếu và phiên bản mới nhất. Không tự căn chỉnh hoặc đổi tỷ lệ tọa độ.',recent:'Danh sách lưu gần đây. Nếu không có nhiều vùng phù hợp, hãy vẽ mới.'}};
const rw=key=>reuseWords[$('lang').value==='vi'?'vi':'ko'][key];
function reuseDraw(){
 reuseTitle.textContent=rw('title');reuseNote.textContent=rw('note');reuseLoad.textContent=rw('load');reuseApply.textContent=rw('apply');reuseRecover.textContent=rw('recover');reuseDiscard.textContent=rw('discard');
 reuseStatus.textContent=reuseMessage?rw(reuseMessage):'';
 reuseLoad.disabled=busy||reuseUnknown||!state;reuseApply.disabled=busy||reuseUnknown||!state||dirty||reportDirty||!reuseList.value;
 reuseList.disabled=busy||reuseUnknown;reuseRecover.hidden=reuseDiscard.hidden=!reuseUnknown;
 reuseRecover.disabled=reuseDiscard.disabled=busy;
 for(const option of reuseList.options){const row=reuseOptions[Number(option.value)];if(row)option.textContent=rw(row.kind)+' '+row.ordinal+(row.display_name?' · '+row.display_name:'')+' · v'+row.version+' · '+row.region_count+' '+rw('regions');}
 if(reuseSource)$('save').textContent=rw('save');
 baselineDraw();
}
async function reuseRequest(path='',method='GET',body){
 const response=await fetch(reuseURL+path,{method,cache:'no-store',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined});
 if(!response.ok)throw Error('reuse_request_unqualified');return response.json();
}
function geometryEqual(a,b){return JSON.stringify(a.map(({label,x,y,width,height})=>({label,x,y,width,height})))===JSON.stringify(b.map(({label,x,y,width,height})=>({label,x,y,width,height})));}
function sameReuseSource(a,b){return !!(a&&b&&['kind','source_id','version','document_sha256'].every(k=>a[k]===b[k])&&['customer','product','view'].every(k=>a.scope?.[k]===b.scope?.[k]));}
function pendingMatches(value){const b=value?.bundle,p=reusePending;return !!(p&&b&&b.revision===p.expected_revision+1&&value.context_sha256===p.expected_context_sha256&&b.confirmation===null&&sameReuseSource(b.geometry_source,p.source)&&geometryEqual(b.regions,p.regions));}
reuseLoad.onclick=()=>act(async()=>{
 const epoch=++reuseEpoch;const value=await reuseRequest();if(epoch!==reuseEpoch||dirty||reportDirty||reuseUnknown)return;
 reuseOptions=value.items;reuseList.replaceChildren();for(let i=0;i<reuseOptions.length;i++){const option=document.createElement('option');option.value=String(i);reuseList.append(option);}reuseMessage='recent';reuseDraw();
});
reuseList.onchange=()=>{reuseEpoch++;namedParent=null;reusePreview.hidden=true;};
reuseApply.onclick=()=>act(async()=>{
 if(dirty||reportDirty||reuseUnknown)return;const row=reuseOptions[Number(reuseList.value)];if(!row)return;
 const epoch=++reuseEpoch,revision=state.bundle?.revision||0,context=state.context_sha256;
 const value=await reuseRequest('/choice?'+new URLSearchParams({kind:row.kind,source_id:row.source_id,version:String(row.version)}));
 if(epoch!==reuseEpoch||dirty||reportDirty||reuseUnknown||revision!==(state.bundle?.revision||0)||context!==state.context_sha256)return;
 if(value.expected_revision!==revision||value.expected_context_sha256!==context||value.regions.length<2||value.regions.length>32)throw Error('reuse_changed');
 namedParent=row.kind==='named_reference'?{reference_id:row.source_id,parent_version:row.version,expected_latest_version:value.latest_version}:null;
 regions=structuredClone(value.regions);selected=regions[0]?.id||null;historical=false;viewedVersion=state.bundle?.revision??null;reuseSource=value;invalidate();reuseMessage='loaded';
 reusePreview.src=value.preview_url;reusePreview.hidden=false;render();
});
async function saveReused(){
 const source=reuseSource;reusePending={...source.source,source:source.source,regions:structuredClone(regions),expected_revision:state.bundle?.revision||0,expected_context_sha256:state.context_sha256};
 const body={kind:source.source.kind,source_id:source.source.source_id,version:source.source.version,expected_revision:reusePending.expected_revision,expected_context_sha256:reusePending.expected_context_sha256,expected_source_sha256:source.source_sha256,regions:reusePending.regions};
 reuseUnknown=true;reuseMessage='unknown';render();
 await reuseRequest('/draft','POST',body); // One explicit write. All recovery is GET-only.
 const value=await api();if(!pendingMatches(value))throw Error('reuse_save_needs_review');apply(value);histories();reuseMessage='loaded';
}
async function resolveReuse(discard){
 if(busy||!reuseUnknown)return;busy=true;render();try{const value=await api();if(discard||pendingMatches(value)){apply(value);histories();reuseMessage='';}else reuseMessage='unknown';}
 catch(_){reuseMessage='unknown';}finally{busy=false;render();}
}
reuseRecover.onclick=()=>resolveReuse(false);reuseDiscard.onclick=()=>resolveReuse(true);

// Geometry-only baselines are separate from original full-frame engine references.
const baselineTitle=document.createElement('h3'),baselineNote=document.createElement('p'),baselineName=document.createElement('input');
const baselineNew=document.createElement('button'),baselineVersion=document.createElement('button'),baselineRecover=document.createElement('button'),baselineMessage=document.createElement('p');
baselineName.maxLength=160;for(const b of [baselineNew,baselineVersion,baselineRecover])b.type='button';
reusePanel.append(baselineTitle,baselineNote,baselineName,baselineNew,baselineVersion,baselineRecover,baselineMessage);
baselineMessage.setAttribute('role','status');let baselineCode='';
const baselineWords={ko:{title:'저장 부위 기준',note:'현재 사진에 저장한 여러 부위의 좌표·이름을 별도 기준으로 저장합니다. 원 전체사진 검사 기준이나 현장 승인이 아닙니다. 기존 버전은 보존되며, 불러오기는 별도 선택이고 사진마다 재확정이 필요합니다.',name:'부위 기준 이름',create:'새 부위 기준으로 저장',version:'선택 부위 기준의 새 버전으로 저장',recover:'기준 저장 결과 읽기 확인',saved:'부위 기준을 저장했습니다. 다른 사진에서 적용하려면 저장 영역 조회 후 버전을 명시적으로 선택하세요.',unknown:'기준 저장 결과 확인이 필요합니다. 이름과 입력은 보존됩니다. 같은 저장을 반복하지 말고 읽기 확인을 누르세요.',invalid:'현재 사진의 여러 부위를 먼저 저장하고 기준 이름·작업자를 입력하세요.'},vi:{title:'Tham chiếu vùng đã lưu',note:'Lưu riêng tọa độ và tên nhiều vùng đã lưu cho ảnh hiện tại. Đây không phải tham chiếu thực thi toàn ảnh hoặc phê duyệt nhà máy. Giữ các phiên bản trước; tải vùng là lựa chọn riêng và mỗi ảnh cần xác nhận lại.',name:'Tên tham chiếu vùng',create:'Lưu thành tham chiếu vùng mới',version:'Lưu phiên bản mới của tham chiếu vùng đã chọn',recover:'Đọc để xác minh kết quả lưu tham chiếu',saved:'Đã lưu tham chiếu vùng. Để áp dụng cho ảnh khác, đọc danh sách vùng rồi chọn rõ phiên bản.',unknown:'Chưa xác định kết quả lưu tham chiếu. Giữ tên và nội dung. Không lưu lặp lại; hãy đọc để xác minh.',invalid:'Lưu nhiều vùng cho ảnh hiện tại trước, rồi nhập tên tham chiếu và người thực hiện.'}};
const bw=k=>baselineWords[$('lang').value==='vi'?'vi':'ko'][k];
function baselineDraw(){
 baselineTitle.textContent=bw('title');baselineNote.textContent=bw('note');baselineName.placeholder=bw('name');baselineName.setAttribute('aria-label',bw('name'));
 baselineNew.textContent=bw('create');baselineVersion.textContent=bw('version')+(namedParent?' · v'+namedParent.parent_version:'');baselineRecover.textContent=bw('recover');baselineMessage.textContent=baselineCode?bw(baselineCode):'';
 const invalid=busy||reuseUnknown||baselineUnknown||dirty||historical||!state?.bundle||state.bundle.regions.length<2;
 baselineNew.disabled=invalid;baselineVersion.disabled=invalid||!namedParent;baselineName.disabled=busy||baselineUnknown;baselineRecover.hidden=!baselineUnknown;baselineRecover.disabled=busy;
}
function baselineAccepted(value){return !!(baselinePending&&value.save_key===baselinePending.save_key&&value.source_photo_id===photoID&&value.source_bundle_revision===baselinePending.expected_revision&&value.source_context_sha256===baselinePending.expected_context_sha256&&value.name===baselinePending.name&&value.actor===baselinePending.actor&&value.kind==='named_geometry_only_not_original_engine_reference'&&value.execution_authority===false);}
async function saveBaseline(version){
 if(busy||baselineUnknown||reuseUnknown||dirty||historical||!state?.bundle||state.bundle.regions.length<2)return;
 const name=baselineName.value.trim(),actor=$('actor').value.trim();if(!name||!actor||(version&&!namedParent)){baselineCode='invalid';baselineDraw();return;}
 busy=true;baselineUnknown=true;baselineCode='unknown';baselinePending={save_key:crypto.randomUUID(),name,actor,expected_revision:state.bundle.revision,expected_context_sha256:state.context_sha256,...(version?namedParent:{reference_id:null,parent_version:null,expected_latest_version:0})};render();
 try{const value=await reuseRequest('/references','POST',baselinePending);if(!baselineAccepted(value))throw Error('baseline_saved_needs_review');baselineUnknown=false;baselineCode='saved';namedParent={reference_id:value.reference_id,parent_version:value.version,expected_latest_version:value.version};}
 catch(_){baselineCode='unknown';}finally{busy=false;render();}
}
baselineNew.onclick=()=>saveBaseline(false);baselineVersion.onclick=()=>saveBaseline(true);
baselineRecover.onclick=async()=>{
 if(busy||!baselineUnknown||!baselinePending)return;busy=true;render();
 try{const value=await reuseRequest('/reference-save/'+baselinePending.save_key);if(baselineAccepted(value)){baselineUnknown=false;baselineCode='saved';namedParent={reference_id:value.reference_id,parent_version:value.version,expected_latest_version:value.version};}}
 catch(_){baselineCode='unknown';}finally{busy=false;render();}
};

// REUSE_GEOMETRY_V1_END

$('add').onclick=()=>document.querySelector('.por-tools button').click();$('remove').onclick=()=>{if(!current())return;regions=regions.filter(r=>r.id!==selected);selected=regions[0]?.id||null;invalidate();render();};
for(const id of ['x','y','w','h'])$(id).onchange=()=>{if(!current()||historical||reuseUnknown)return;const v=['x','y','w','h'].map(k=>Number($(k).value)),b=[v[0],v[1],v[0]+v[2],v[1]+v[3]];if(['x','y','w','h'].some(k=>!$(k).value.trim())||!productOperatorValid(b,size())){$('message').textContent=tr('error');return;}Object.assign(current(),{x:v[0],y:v[1],width:v[2],height:v[3]});invalidate();render();};
$('regionName').oninput=()=>{if(!current()||historical||reuseUnknown)return;current().label=$('regionName').value;invalidate();};$('regionName').onchange=render;
$('save').onclick=()=>act(async()=>{if(reuseSource){await saveReused();return;}apply(await api('','PUT',{expected_revision:state.bundle?.revision||0,expected_context_sha256:state.context_sha256,regions}));histories();});
$('confirm').onclick=()=>act(async()=>{apply(await api('/confirm','POST',{expected_revision:state.bundle.revision,expected_context_sha256:state.context_sha256,actor:$('actor').value}));histories();});
$('map').onclick=()=>{if(dirty||historical||!state?.confirmation_current)return;act(async()=>{apply(await api('/map','POST',{bundle_revision:state.bundle.revision,source_analysis_id:$('source').value}));histories();});};
$('report').onclick=()=>act(async()=>{report=await api('/report/'+$('history').value);notes=structuredClone(report.operator_report.regions);reportDirty=false;renderReport();});
$('saveReport').onclick=()=>act(async()=>{captureNotes();report=await api('/report/'+report.mapping.mapping_id,'PUT',{expected_report_revision:report.operator_report.revision,regions:notes});notes=structuredClone(report.operator_report.regions);reportDirty=false;});
$('print').onclick=()=>{if(reportDirty||busy){notify('unsavedReport');return;}renderReport();window.print();};$('lang').onchange=()=>{captureNotes();histories();render();};
const fresh=document.createElement('button');fresh.id='freshSources';fresh.onclick=()=>act(async()=>{await loadSources();});$('source').before(fresh);
const versions=document.createElement('select');versions.id='bundleVersions';versions.onchange=()=>act(async()=>{if(dirty){versions.value=String(viewedVersion);return;}const revision=Number(versions.value);viewedVersion=revision;if(revision===state.bundle?.revision){regions=structuredClone(state.bundle.regions);historical=false;}else{const old=await api('/revisions/'+revision);regions=structuredClone(old.regions);historical=true;}selected=regions[0]?.id||null;report=null;$('reportPanel').hidden=true;notify(historical?'past':'saved');});$('regions').before(versions);
window.addEventListener('beforeunload',event=>{if(dirty||reportDirty||reuseUnknown||baselineUnknown){event.preventDefault();event.returnValue='';}});
act(async()=>{apply(await api());await loadSources();histories();});
})();
