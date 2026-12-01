/* Explicit original-profile report UI; no original inspection/write endpoint. */
(() => {
  'use strict';
  if (window.__productCodexProfilesV2) return;
  const $=id=>document.getElementById(id),main=$('profileReport');
  const profile=main?.dataset.profile,key=main?.dataset.selection;
  const uuid=/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/,sha=/^[0-9a-f]{64}$/;
  if(!main){
    // The original named Team page keeps its exact typed report controls.
    // This explicit GET link reaches the separate no-eligible-type scope;
    // the server requalifies the original map and refuses typed-positive maps.
    const panel=$('reportPanel'),history=$('history');
    if(panel&&history&&!$('teamProfileFollowupLink')){
      const link=document.createElement('a');link.id='teamProfileFollowupLink';
      const update=()=>{const lang=$('lang')?.value==='vi'?'vi':'ko',key=history.value;
        link.textContent=lang==='ko'?'유형 없이 처리된 결과의 관찰·확인 문안':'Nội dung quan sát · kiểm tra cho kết quả không có loại lỗi';
        link.hidden=!uuid.test(key||'');link.href=link.hidden?'#':'/product-profile-reports/team-followup/'+key+'?lang='+lang;};
      link.onclick=event=>{update();if(link.hidden)event.preventDefault();};
      history.addEventListener('change',update);$('lang')?.addEventListener('change',update);panel.append(link);update();
    }
    return;
  }
  if(!['thread','surface','team-followup'].includes(profile)||!uuid.test(key||''))return;
  window.__productCodexProfilesV2=true;
  const base='/api/product-profile-reports/'+profile+'/'+key;
  let snapshot=null,loaded=null,loadedRevision=null,loadedLanguage=null,pending=null,attempt=null,scope='',busy=false,controlBusy=false,dirty=false,unknown=false,stopped=false,cancelSent=false;
  const lang=()=>$('lang').value==='vi'?'vi':'ko';
  const words={ko:{busy:'원 요청을 처리하고 있습니다.',failed:'읽지 못했습니다. 초안을 유지합니다. 명시적으로 다시 읽으십시오.',unknown:'원 응답을 확인하지 못했습니다. 같은 생성을 반복하지 말고 상태 또는 저장 차수를 읽으십시오.',saved:'선택한 저장 차수를 읽었습니다.',pending:'수정 초안이 있습니다. 저장 전 PDF는 선택한 저장본입니다.',unready:'현재 원 검사 결과의 문안 생성은 준비되지 않았습니다.',cause_ko:'원인 · 한국어',cause_vi:'원인 · 베트남어',action_ko:'조치 · 한국어',action_vi:'조치 · 베트남어',followup_ko:'확인할 내용 · 한국어',followup_vi:'확인할 내용 · 베트남어'},vi:{busy:'Đang xử lý yêu cầu gốc.',failed:'Không đọc được. Giữ bản nháp; hãy chủ động đọc lại.',unknown:'Chưa xác nhận phản hồi. Không gửi lại; hãy đọc trạng thái hoặc bản đã lưu.',saved:'Đã đọc phiên bản lưu được chọn.',pending:'Có bản nháp. PDF dùng bản lưu được chọn trước khi lưu thay đổi.',unready:'Chưa đủ điều kiện tạo nội dung cho kết quả gốc hiện tại.',cause_ko:'Nguyên nhân · Hàn',cause_vi:'Nguyên nhân · Việt',action_ko:'Biện pháp · Hàn',action_vi:'Biện pháp · Việt',followup_ko:'Nội dung kiểm tra · Hàn',followup_vi:'Nội dung kiểm tra · Việt'}};
  Object.assign(words.ko,{title:'원 검사 결과와 문안',read:'문안 읽기',generate:'문안 생성',status:'생성 상태 확인',cancel:'새 문안 취소',save:'수정 문안 저장',author:'작업자',versions:'보고서 차수',pdf:'PDF 다운로드',original:'원 검사 화면'});
  Object.assign(words.vi,{title:'Kết quả gốc và nội dung',read:'Đọc nội dung',generate:'Tạo nội dung',status:'Xem trạng thái tạo',cancel:'Hủy nội dung mới',save:'Lưu bản sửa',author:'Người sửa',versions:'Phiên bản báo cáo',pdf:'Tải PDF',original:'Giao diện kiểm tra gốc'});
  Object.assign(words.ko,{cancelled:'새 문안 요청을 취소했습니다. 기존 검사와 저장 보고서는 유지됩니다.'});
  Object.assign(words.vi,{cancelled:'Đã hủy yêu cầu nội dung mới. Giữ nguyên kiểm tra gốc và báo cáo đã lưu.'});
  const terminalMessage=value=>value?.terminal===true&&value.cancel_requested===true&&value.state==='CANCELLED_RESULT_DISCARDED_AFTER_OWNED_TERMINAL'?'cancelled':'unready';
  const say=name=>{$('message').textContent=words[lang()][name];};
  const fields=['cause_ko','cause_vi','action_ko','action_vi','followup_ko','followup_vi'];
  const version=()=>{const text=$('versions').value;if(!/^[1-9][0-9]{0,6}$/.test(text))throw Error('select_saved_revision');const v=Number(text);if(v>1000000)throw Error('select_saved_revision');return v;};
  const storage=()=> 'product-codex-profiles-v1:'+scope+':'+profile+':'+key;
  const stable=v=>JSON.stringify(v);
  function remember(){if(sha.test(scope)){try{if(attempt)sessionStorage.setItem(storage(),JSON.stringify(attempt));else sessionStorage.removeItem(storage());}catch{}}}
  function adoptAttempt(fresh){
    if(fresh.operation_scope===null)return;
    if(!sha.test(fresh.operation_scope)||!sha.test(fresh.binding_once_key))throw Error('qualified_profile_scope');
    if(scope&&scope!==fresh.operation_scope&&(unknown||dirty||pending||attempt?.terminal===false))throw Error('preserve_previous_operation');
    scope=fresh.operation_scope;
    let prior=null;try{prior=JSON.parse(sessionStorage.getItem(storage())||'null');}catch{}
    const row=fresh.original_request||fresh.active_request;
    if(row){
      if(!uuid.test(row.idempotency_key||'')||row.mapping_id!==key)throw Error('same_selected_original_request');
      attempt={id:row.idempotency_key,scope,terminal:row.status.terminal===true};cancelSent=row.status.cancel_requested===true;
      if(!attempt.terminal)unknown=true;
    }else if(prior&&uuid.test(prior.id||'')&&prior.scope===scope&&prior.terminal===false){attempt=prior;unknown=true;}
    else if(!unknown&&fresh.operation_active!==true){attempt=null;cancelSent=false;}
    remember();
  }
  function pdfLink(){
    let selected=null;try{selected=version();}catch{}
    const ready=!busy&&!controlBusy&&!unknown&&!dirty&&!stopped&&loaded!==null&&loadedRevision!==null&&selected===loadedRevision&&lang()===loadedLanguage;
    $('pdf').hidden=!ready;
    $('pdf').href=ready?base+'/pdf?revision='+loadedRevision+'&lang='+loadedLanguage:'';
  }
  function invalidatePDF(){loadedRevision=null;loadedLanguage=null;$('pdf').hidden=true;$('pdf').href='';labels();}
  function labels(){
    const text=words[lang()];
    for(const id of ['title','read','generate','status','cancel','save','saved','pdf'])if($(id))$(id).textContent=text[id==='saved'?'read':id];
    if($('authorLabel'))$('authorLabel').textContent=text.author;
    if($('versionLabel'))$('versionLabel').textContent=text.versions;
    if($('originalLink'))$('originalLink').textContent=text.original;
    if($('nativePreview'))$('nativePreview').title=text.title;
    $('generate').disabled=busy||unknown||dirty||attempt!==null||snapshot?.generation_enabled!==true;
    $('read').disabled=busy;$('saved').disabled=busy;
    $('status').disabled=controlBusy||!attempt;
    $('cancel').disabled=controlBusy||!attempt||attempt.terminal===true||cancelSent;
    $('save').disabled=busy||unknown||!dirty||!loaded||!snapshot||Number($('versions').value)!==snapshot.binding.report_revision||snapshot.current!==true;
    $('author').disabled=busy;$('versions').disabled=busy;$('lang').disabled=busy;
    for(const area of $('editor').querySelectorAll('textarea'))area.disabled=busy;
    pdfLink();
  }
  async function api(suffix,method='GET',body=null){
    const response=await fetch(base+'/'+suffix,{method,credentials:'same-origin',redirect:'error',cache:'no-store',headers:body===null?{}:{'Content-Type':'application/json'},body:body===null?null:JSON.stringify(body)});
    if(!response.ok)throw Error('profile_report_request_failed');return response.json();
  }
  function renderText(value){
    $('editor').replaceChildren();
    for(const row of value?.regions||[]){
      const group=document.createElement('fieldset'),legend=document.createElement('legend');legend.textContent=row.region_ref;group.append(legend);
      for(const name of fields){if(typeof row[name]!=='string')continue;
        const label=document.createElement('label'),area=document.createElement('textarea');label.textContent=words[lang()][name];area.value=row[name];area.maxLength=1800;area.dataset.region=row.region_ref;area.dataset.field=name;
        area.addEventListener('input',()=>{dirty=true;say('pending');labels();});label.append(area);group.append(label);
      }$('editor').append(group);
    }
  }
  async function fresh(){
    const value=await api('snapshot');if(stopped)throw Error('closed_page');adoptAttempt(value);return value;
  }
  function preview(revision=null){
    const frame=$('nativePreview');if(!frame)return;
    const target=base+'/native?lang='+lang()+(revision===null?'':'&revision='+revision);
    if(frame.dataset.source!==target){frame.dataset.source=target;frame.src=target;}
  }
  async function savedRead(revision,expected=null){
    const requestedLanguage=lang();
    const value=await api('saved?revision='+revision+'&lang='+requestedLanguage);
    const current=await fresh();
    if(stopped||lang()!==requestedLanguage||value.report_revision!==revision)throw Error('same_saved_revision');
    if(expected&&(value.current!==true||current.binding.report_revision!==revision||value.text_origin!=='operator_edited_generated_text'||value.actor_declaration!==expected.actor||stable(value.text?.regions)!==stable(expected.text.regions)))throw Error('pending_edit_readback');
    if(!expected&&dirty){say('pending');return;}
    snapshot=current;$('originalSummary').textContent=current.original_result_summary[lang()];
    loaded=value.text;$('versions').value=String(revision);renderText(loaded);
    const historical=revision!==current.binding.report_revision||value.current!==true;
    for(const area of $('editor').querySelectorAll('textarea'))area.readOnly=historical;
    $('content').innerHTML=value.html||''; // Source-qualified code-escaped fragment, never model HTML.
    loadedLanguage=requestedLanguage;loadedRevision=revision; // Publish only this exact revision/language after saved and fresh snapshot validate.
    preview(revision);
    if(expected){pending=null;unknown=false;dirty=false;}
    say(unknown?'unknown':'saved');
  }
  async function run(fn){if(busy||stopped)return;busy=true;labels();say('busy');try{await fn();}catch{say(unknown?'unknown':'failed');}finally{busy=false;labels();}}
  async function control(fn){if(controlBusy||stopped)return;controlBusy=true;labels();say('busy');try{await fn();}catch{say('unknown');}finally{controlBusy=false;labels();}}
  async function read(){
    if(pending&&unknown){await savedRead(pending.expected_binding.report_revision+1,pending);return;}
    if(dirty){say('pending');return;}
    const value=await fresh();snapshot=value;
    $('originalSummary').textContent=value.original_result_summary[lang()];
    const revision=value.binding.report_revision;$('versions').value=String(revision||'');
    if(revision>0)await savedRead(revision);else{loaded=null;loadedRevision=null;loadedLanguage=null;renderText(null);$('content').replaceChildren();$('pdf').hidden=true;preview();say(value.generation_enabled?'saved':terminalMessage(value.original_request?.status||value.active_request?.status));}
  }
  $('read').onclick=()=>run(read);
  $('saved').onclick=()=>run(async()=>{if(unknown&&pending)await savedRead(pending.expected_binding.report_revision+1,pending);else await savedRead(version());});
  $('generate').onclick=()=>run(async()=>{
    if(dirty||unknown||attempt||snapshot?.generation_enabled!==true)throw Error('explicit_current_generation_only');
    say('busy'); // Request processing has begun; the CLI has not necessarily started.
    const value=await fresh();if(stable(value.binding)!==stable(snapshot.binding)||value.generation_enabled!==true||attempt)throw Error('current_profile_changed');
    attempt={id:crypto.randomUUID(),scope,terminal:false};cancelSent=false;remember();labels();say('busy');
    try{
      const result=await api('generate','POST',{expected_binding:value.binding,idempotency_key:attempt.id});
      if(result.original_attempt){if(!uuid.test(result.original_attempt))throw Error('original_request');attempt.id=result.original_attempt;}
      attempt.terminal=result.terminal===true;remember();
      if(result.state==='SAVED_GENERATED_REPORT')await savedRead(result.report_revision);
      else if(!result.terminal)unknown=true;
      else say(terminalMessage(result));
    }catch{unknown=true;throw Error('generation_unknown');}
  });
  $('status').onclick=()=>control(async()=>{
    const result=await api('status?attempt='+attempt.id);
    attempt.terminal=result.terminal===true;cancelSent=result.cancel_requested===true;remember();
    if(!result.terminal){unknown=true;say('busy');return;}
    if(busy){say('busy');return;} // Do not adopt over a tracked editor/read/write.
    if(result.state==='SAVED_GENERATED_REPORT')await run(async()=>{await savedRead(result.report_revision);unknown=false;});
    else{unknown=false;say(terminalMessage(result));}
  });
  $('cancel').onclick=()=>control(async()=>{
    if(cancelSent||attempt?.terminal)return;cancelSent=true;labels();
    const result=await api('cancel','POST',{idempotency_key:attempt.id});say(result.terminal===true?terminalMessage(result):'busy');
  });
  $('save').onclick=()=>run(async()=>{
    if(!loaded||!snapshot||unknown||!dirty||!$('author').value.trim())throw Error('explicit_profile_edit');
    const rows=structuredClone(loaded.regions);
    for(const area of $('editor').querySelectorAll('textarea')){const row=rows.find(r=>r.region_ref===area.dataset.region);if(!row)throw Error('same_region');row[area.dataset.field]=area.value;}
    pending={expected_binding:structuredClone(snapshot.binding),text:{binding_sha256:snapshot.binding_sha256,regions:rows},actor:$('author').value.trim()};
    try{
      const result=await api('text','PUT',pending);unknown=true;
      if(result.state!=='SAVED_GENERATED_REPORT'||result.report_revision!==pending.expected_binding.report_revision+1)throw Error('exact_next_Rn');
      await savedRead(result.report_revision,pending);
    }catch{unknown=true;throw Error('edit_unknown_keep_draft');}
  });
  $('versions').addEventListener('input',invalidatePDF);
  $('versions').addEventListener('change',invalidatePDF);
  $('lang').addEventListener('change',()=>{invalidatePDF();if(!dirty&&!unknown&&!busy)run(async()=>{if(loaded)await savedRead(version());else await read();});});
  window.addEventListener('beforeunload',event=>{if(dirty||unknown){event.preventDefault();event.returnValue='';}});
  window.addEventListener('pagehide',()=>{stopped=true;});
  const style=document.createElement('style');style.textContent='button,input,select{min-height:40px;margin:6px}textarea{display:block;min-height:80px;width:100%;box-sizing:border-box}h2,h3,h4,h5{break-after:avoid-page;page-break-after:avoid}@media print{#editor,button,input,select,#pdf{display:none}}';document.head.append(style);
  labels();run(read); // GET only. Never submit a generation on page entry/reload.
})();
