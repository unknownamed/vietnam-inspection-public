'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const words = {
    ko: {title:'Thread 조건부 유형 검토',scope:'검토자가 확정한 의심 ROI의 두 유형 비교 · 개발용',photo:'원본 사진 등록',format:'RGB PNG · 2448 × 2048. 사진에서 영역을 그리거나 위치·크기를 입력하세요.',save:'영역 저장',confirm:'영역 확정',inspect:'조건부 유형 분석',history:'이전 결과',actor:'검토자 이름',draft:'영역 수정 중 · 저장 후 다시 확정하세요.',review:'영역을 확인하고 명시적으로 확정하세요.',ready:'확정한 영역을 분석할 수 있습니다.',running:'확정한 영역을 분석하고 있습니다.',complete:'조건부 유형 결과',report:'보고서',evidence:'실행 근거',limit:'검토자 ROI의 정확도와 자동 검출부터의 유형 성능은 아직 평가하지 않았습니다.',failure:'요청을 완료하지 못했습니다. 현재 상태를 다시 확인하세요.'},
    vi: {title:'Đánh giá loại lỗi ren có điều kiện',scope:'So sánh hai loại lỗi trong ROI nghi vấn đã duyệt · Dùng cho phát triển',photo:'Đăng ký ảnh gốc',format:'PNG RGB · 2448 × 2048. Vẽ vùng trên ảnh hoặc nhập vị trí và kích thước.',save:'Lưu vùng',confirm:'Xác nhận vùng',inspect:'Phân tích loại lỗi',history:'Kết quả trước',actor:'Tên người duyệt',draft:'Đang sửa vùng · Lưu và xác nhận lại.',review:'Kiểm tra và xác nhận vùng.',ready:'Có thể phân tích vùng đã xác nhận.',running:'Đang phân tích vùng đã xác nhận.',complete:'Kết quả loại lỗi có điều kiện',report:'Báo cáo',evidence:'Bằng chứng thực thi',limit:'Chưa đánh giá độ chính xác trên ROI do người duyệt chọn hoặc toàn bộ quy trình phát hiện.',failure:'Không thể hoàn tất yêu cầu. Vui lòng kiểm tra lại trạng thái.'}
  };
  Object.assign(words.ko,{recent:'최근 검사',refresh:'목록 새로고침',recentOrder:'등록 순서 · 최신 50건',choose:'검사 선택',confirmed:'확정',unconfirmed:'확정 전',previous:'이전 결과',regionVersion:'영역 버전'});
  Object.assign(words.vi,{recent:'Lần kiểm tra gần đây',refresh:'Làm mới danh sách',recentOrder:'Theo thứ tự đăng ký · 50 lần gần nhất',choose:'Chọn lần kiểm tra',confirmed:'Đã xác nhận',unconfirmed:'Chưa xác nhận',previous:'Kết quả trước',regionVersion:'Phiên bản vùng'});
  const evidenceLabels = {
    ko:{request_sha256:'확정 영역',crop_binding_sha256:'영역 처리',feature_sha256:'영상 특징',checkpoint_sha256:'유형 모델',owned_receipt_sha256:'실행 기록'},
    vi:{request_sha256:'Vùng đã xác nhận',crop_binding_sha256:'Xử lý vùng ảnh',feature_sha256:'Đặc trưng ảnh',checkpoint_sha256:'Mô hình loại lỗi',owned_receipt_sha256:'Biên bản thực thi'}
  };
  let state=null, draft=null, dirty=false, current=null, generation=0, busy=false, drag=null, recentRows=[];
  const text = key => words[$('lang').value][key];
  const base = () => '/api/thread/inspections/'+encodeURIComponent(state.inspection_id);
  function clearResult(){current=null;$('result').hidden=true;$('result').replaceChildren();}
  function invalidate(){generation++;dirty=true;clearResult();render();}
  async function request(url, method='GET', body){
    const options={method};
    if(body!==undefined){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
    const response=await fetch(url,options);const value=await response.json();
    if(!response.ok)throw new Error(text('failure')+' ('+response.status+')');
    return value;
  }
  function paint(){
    const r=$('roi');if(!draft){r.setAttribute('width','0');return;}
    const [x0,y0,x1,y1]=draft;
    for(const [k,v] of Object.entries({x:x0,y:y0,width:x1-x0,height:y1-y0}))r.setAttribute(k,String(v));
    for(const [id,v] of [['x',x0],['y',y0],['w',x1-x0],['h',y1-y0]])$(id).value=String(Math.round(v));
  }
  function showResult(){
    if(!current)return;
    const section=$('result');section.replaceChildren();section.hidden=false;
    const title=document.createElement('p');title.textContent=text('complete');
    const label=document.createElement('strong');label.textContent=current.labels[$('lang').value];
    const limit=document.createElement('p');limit.className='muted';limit.textContent=text('limit');
    const a=document.createElement('a');a.textContent=text('report');a.href=base()+'/results/'+encodeURIComponent(current.result_id)+'/report?lang='+$('lang').value;a.target='_blank';a.rel='noopener';
    const detail=document.createElement('details'),summary=document.createElement('summary');summary.textContent=text('evidence');detail.append(summary);
    for(const [key,value] of Object.entries(current.evidence)){const p=document.createElement('p');p.textContent=evidenceLabels[$('lang').value][key]+': '+value;detail.append(p);}
    section.append(title,label,limit,a,detail);
  }
  function render(){
    document.documentElement.lang=$('lang').value;
    for(const node of document.querySelectorAll('[data-text]'))node.textContent=text(node.dataset.text);
    $('actor').placeholder=text('actor');$('workspace').hidden=!state;
    $('save').disabled=!state||!draft||!dirty;
    $('confirm').disabled=!state||dirty||!draft||!!state.confirmation;
    $('inspect').disabled=!state||dirty||!state.confirmation||busy;
    $('status').textContent=!state?'':text(dirty?'draft':busy?'running':state.confirmation?'ready':'review');
    paint();showResult();renderRecent();
  }
  function renderRecent(){
    const select=$('recent'),selected=state?state.inspection_id:select.value;
    select.replaceChildren();const empty=document.createElement('option');empty.value='';empty.textContent=text('choose');select.append(empty);
    for(const row of recentRows){const option=document.createElement('option');option.value=row.inspection_id;option.textContent=row.inspection_id.slice(0,8)+' · '+text('regionVersion')+' '+row.roi_revision+' · '+text(row.confirmation_current?'confirmed':'unconfirmed');select.append(option);}
    select.value=recentRows.some(row=>row.inspection_id===selected)?selected:'';
  }
  async function loadRecent(){
    const value=await request('/api/thread/inspections');
    if(value.order!=='newest_registered_first'||value.limit!==50||!Array.isArray(value.inspections)||value.inspections.length>50)throw new Error(text('failure'));
    recentRows=value.inspections;renderRecent();
  }
  async function restore(identity){
    const token=++generation;state=null;draft=null;dirty=false;drag=null;clearResult();$('history').replaceChildren();render();
    if(!identity)return;
    const value=await request('/api/thread/inspections/'+encodeURIComponent(identity)+'/resume');
    if(token!==generation)return;
    state=value.inspection;draft=state.roi_xyxy?state.roi_xyxy.slice():null;current=value.current_record;
    $('actor').value=state.confirmation?state.confirmation.confirmed_by:'';
    $('photo').src=base()+'/photo';render();await history();
  }
  async function history(){
    if(!state)return;const id=state.inspection_id,rows=await request(base()+'/results');if(!state||state.inspection_id!==id)return;
    $('history').replaceChildren();for(const row of rows){if(current&&row.result_id===current.result_id)continue;const a=document.createElement('a');a.textContent=text('previous')+' · '+text('regionVersion')+' '+row.roi_revision+' · '+row.labels[$('lang').value];a.href=base()+'/results/'+encodeURIComponent(row.result_id)+'/report?lang='+$('lang').value;a.target='_blank';a.rel='noopener';$('history').append(a);}
  }
  const safe = fn => async(...args)=>{try{$('error').textContent='';await fn(...args);}catch(error){$('error').textContent=error.message;}};
  $('upload').onchange=safe(async()=>{
    const file=$('upload').files[0];if(!file)return;generation++;state=null;draft=null;dirty=false;clearResult();render();
    const response=await fetch('/api/thread/inspections',{method:'POST',headers:{'Content-Type':'image/png'},body:await file.arrayBuffer()});
    if(!response.ok)throw new Error(text('failure')+' ('+response.status+')');
    state=await response.json();$('photo').src=base()+'/photo';$('history').replaceChildren();render();await loadRecent();
  });
  for(const id of ['x','y','w','h'])$(id).oninput=()=>{const x=Number($('x').value),y=Number($('y').value),w=Number($('w').value),h=Number($('h').value);draft=[x,y,x+w,y+h];invalidate();};
  function point(event){const rect=$('overlay').getBoundingClientRect();return [Math.round(Math.max(0,Math.min(2448,(event.clientX-rect.left)*2448/rect.width))),Math.round(Math.max(0,Math.min(2048,(event.clientY-rect.top)*2048/rect.height)))];}
  $('overlay').onpointerdown=event=>{if(!state)return;const p=point(event);drag={start:p,old:draft?draft.slice():null,move:!!draft&&p[0]>=draft[0]&&p[0]<=draft[2]&&p[1]>=draft[1]&&p[1]<=draft[3]};$('overlay').setPointerCapture(event.pointerId);invalidate();};
  $('overlay').onpointermove=event=>{if(!drag)return;const p=point(event),[x,y]=drag.start;if(drag.move){const o=drag.old,w=o[2]-o[0],h=o[3]-o[1],nx=Math.max(0,Math.min(2448-w,o[0]+p[0]-x)),ny=Math.max(0,Math.min(2048-h,o[1]+p[1]-y));draft=[nx,ny,nx+w,ny+h];}else draft=[Math.min(x,p[0]),Math.min(y,p[1]),Math.max(x,p[0]),Math.max(y,p[1])];paint();};
  $('overlay').onpointerup=()=>{drag=null;render();};$('overlay').onpointercancel=()=>{drag=null;render();};
  $('save').onclick=safe(async()=>{const id=state.inspection_id,token=++generation,value=await request(base()+'/roi','PUT',{expected_revision:state.revision,roi_xyxy:draft});if(!state||state.inspection_id!==id)return;state=value;if(token===generation){dirty=false;draft=value.roi_xyxy;}clearResult();render();await history();await loadRecent();});
  $('confirm').onclick=safe(async()=>{const id=state.inspection_id,token=++generation,value=await request(base()+'/confirm','POST',{expected_revision:state.revision,actor:$('actor').value});if(!state||state.inspection_id!==id)return;state=value;if(token!==generation)dirty=true;render();await loadRecent();});
  $('inspect').onclick=safe(async()=>{
    const id=state.inspection_id,revision=state.revision,token=generation;busy=true;render();
    try{const value=await request(base()+'/inspect','POST',{expected_revision:revision});if(state&&state.inspection_id===id&&state.revision===revision&&generation===token&&!dirty){current=value.record;render();}}
    finally{busy=false;render();await history();}
  });
  $('recent').onchange=safe(async()=>{await restore($('recent').value);});
  $('refresh').onclick=safe(loadRecent);
  $('lang').onchange=safe(async()=>{render();await history();});render();safe(loadRecent)();
})();
