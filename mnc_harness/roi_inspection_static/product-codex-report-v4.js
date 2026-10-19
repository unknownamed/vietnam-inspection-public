/* Explicit product report generation/read/edit only. No vision or service route. */
(() => {
  'use strict';
  if (window.__productCodexOperationV1) return;
  const $ = id => document.getElementById(id), panel = $('reportPanel');
  const photo = document.querySelector('main[data-photo]')?.dataset.photo;
  const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
  if (!uuid.test(photo || '') || !panel) return;
  window.__productCodexOperationV1 = true;
  const node = (tag, text) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; return n; };
  const box = node('section'), heading = node('h3'), read = node('button'), generate = node('button');
  const status = node('button'), cancel = node('button'), save = node('button'), message = node('p');
  const author = node('input'), editor = node('div'), saved = node('div');
  for (const b of [read, generate, status, cancel, save]) b.type = 'button';
  author.maxLength = 80;
  box.append(heading, read, generate, status, cancel, author, save, message, editor, saved);
  panel.append(box);
  const lex = {
    ko: {title:'유형 · 원인 · 조치', read:'문안 읽기', generate:'원인·조치 문안 생성', status:'생성 상태 확인', cancel:'새 문안 취소',
      save:'수정 문안 새 차수 저장', author:'수정 작업자', busy:'원 요청을 처리하고 있습니다.',
      unknown:'응답을 확인하지 못했습니다. 같은 생성을 반복하지 말고 상태나 저장 차수를 읽으십시오.',
      failed:'읽지 못했습니다. 입력한 문안은 유지됩니다. 명시적으로 다시 읽으십시오.',
      changed:'사진·부위·차수가 바뀌었습니다. 해당 보고서를 다시 읽으십시오.',
      saved:'새 보고서 차수에 저장했습니다. 보고서 차수에서 선택해 다시 열 수 있습니다.',
      ready:'저장된 문안을 읽었습니다.', pending:'수정 초안이 있습니다. 저장 전에는 이전 저장본을 인쇄합니다.',
      disabled:'현재 이 보고서의 생성 권한이나 확정된 결과가 준비되지 않았습니다.',
      cause_ko:'원인 · 한국어', cause_vi:'원인 · 베트남어', action_ko:'조치 · 한국어', action_vi:'조치 · 베트남어'},
    vi: {title:'Loại lỗi · Nguyên nhân · Biện pháp',read:'Đọc nội dung',generate:'Tạo nội dung nguyên nhân · biện pháp',
      status:'Xem trạng thái tạo',cancel:'Hủy nội dung mới',save:'Lưu bản sửa thành phiên bản mới',author:'Người sửa',
      busy:'Đang xử lý yêu cầu gốc.',unknown:'Chưa xác nhận phản hồi. Không gửi lại; hãy đọc trạng thái hoặc bản đã lưu.',
      failed:'Không đọc được. Bản nháp được giữ lại; hãy chủ động đọc lại.',changed:'Ảnh, vùng hoặc phiên bản đã thay đổi. Hãy đọc lại báo cáo.',
      saved:'Đã lưu phiên bản báo cáo mới; có thể chọn và mở lại.',ready:'Đã đọc nội dung lưu.',
      pending:'Có bản sửa chưa lưu. Bản in dùng nội dung đã lưu trước đó.',disabled:'Quyền tạo hoặc kết quả xác nhận chưa sẵn sàng.',
      cause_ko:'Nguyên nhân · Hàn',cause_vi:'Nguyên nhân · Việt',action_ko:'Biện pháp · Hàn',action_vi:'Biện pháp · Việt'}
  };
  let snapshot = null, loaded = null, pending = null, attempt = null, inFlight = false, dirty = false, unknown = false;
  let context = '', stopped = false, controlBusy=false, cancelSent=false, otherDraft=false, adoption=null;
  const originalReport=$('report')?.onclick;
  let operationScope='';
  const sha=/^[0-9a-f]{64}$/;
  const storageKey=()=> 'product-codex-operation-v1:'+operationScope+':'+photo;
  function rememberAttempt(){if(sha.test(operationScope)){try{if(attempt)sessionStorage.setItem(storageKey(),JSON.stringify(attempt));else sessionStorage.removeItem(storageKey());}catch{}}}
  function serverAttempt(fresh,key){
    if(!sha.test(fresh.operation_scope)||!sha.test(fresh.binding_once_key))throw Error('qualified_operation_scope_missing');
    if(operationScope&&operationScope!==fresh.operation_scope&&(dirty||unknown||pending||attempt?.terminal===false))throw Error('preserve_other_operation_unknown');
    operationScope=fresh.operation_scope;
    let prior=null;try{prior=JSON.parse(sessionStorage.getItem(storageKey())||'null');}catch{}
    const valid=v=>v&&uuid.test(v.id||'')&&uuid.test(v.key||'')&&v.scope===operationScope;
    const row=fresh.original_request||fresh.active_request;
    if(row){
      if(!uuid.test(row.idempotency_key||'')||!uuid.test(row.mapping_id||''))throw Error('original_request_identity_missing');
      const wasUnknown=unknown||(valid(prior)&&prior.id===row.idempotency_key&&prior.terminal===false);
      attempt={id:row.idempotency_key,key:row.mapping_id,scope:operationScope,
        once_key:fresh.binding_once_key,terminal:row.status.terminal===true};
      cancelSent=row.status.cancel_requested===true;
      if(wasUnknown||!attempt.terminal)unknown=true;
    }else if(valid(prior)&&prior.terminal===false){attempt=prior;unknown=true;}
    else if(fresh.operation_active!==true&&!unknown){attempt=null;cancelSent=false;}
    rememberAttempt();
  }
  const language = () => $('lang')?.value === 'vi' ? 'vi' : 'ko';
  const t = key => lex[language()][key];
  const selection = () => [photo, $('history')?.value || '', $('reportVersions')?.value || '0'].join('|');
  const bound = () => context && context === selection();
  const map = () => $('history')?.value || '';
  const base = key => '/api/product-codex-report/'+photo+'/'+key;
  const stable = value => JSON.stringify(value);
  const fields = ['cause_ko','cause_vi','action_ko','action_vi'];
  function labels() {
    heading.textContent=t('title');read.textContent=t('read');generate.textContent=t('generate');status.textContent=t('status');
    cancel.textContent=t('cancel');save.textContent=t('save');author.placeholder=t('author');author.setAttribute('aria-label',t('author'));
    generate.disabled=inFlight||unknown||dirty||!bound()||snapshot?.generation_enabled!==true||attempt!==null||otherDraft||Number($('reportVersions')?.value||'0')!==snapshot?.binding?.report_revision;
    read.disabled=inFlight;status.disabled=controlBusy||!attempt;cancel.disabled=controlBusy||!attempt||cancelSent;
    save.disabled=inFlight||unknown||!dirty||!bound()||!loaded||!snapshot||Number($('reportVersions')?.value||'0')!==snapshot?.binding?.report_revision;
    const editingOwned=inFlight||adoption!==null;author.disabled=editingOwned;
    for(const area of editor.querySelectorAll('textarea'))area.disabled=editingOwned;
  }
  async function api(path, method='GET', body=null) {
    const response=await fetch(path,{method,credentials:'same-origin',cache:'no-store',redirect:'error',
      headers:body===null?{}:{'Content-Type':'application/json'},body:body===null?null:JSON.stringify(body)});
    if(!response.ok)throw Error('report_request_failed');return response.json();
  }
  function mark() {dirty=true;message.textContent=t('pending');labels();}
  function renderText(value) {
    editor.replaceChildren();
    for(const row of value?.regions || []) {
      const group=node('fieldset'), title=node('legend',row.region_ref);group.append(title);
      for(const field of fields) {
        const label=node('label',t(field)), area=node('textarea');area.value=row[field];area.maxLength=1800;
        area.dataset.region=row.region_ref;area.dataset.field=field;area.addEventListener('input',mark);label.append(area);group.append(label);
      }
      editor.append(group);
    }
  }
  function draft() {
    if(!loaded||!snapshot)throw Error('no_current_text');
    const rows=structuredClone(loaded.regions);
    for(const field of editor.querySelectorAll('textarea')) {
      const row=rows.find(r=>r.region_ref===field.dataset.region);if(!row)throw Error('changed');row[field.dataset.field]=field.value;
    }
    return {binding_sha256:snapshot.binding_sha256,regions:rows};
  }
  async function action(fn) {
    if(inFlight||stopped)return;inFlight=true;labels();
    try{await fn();}catch{message.textContent=t(unknown?'unknown':'failed');}
    finally{inFlight=false;labels();}
  }
  async function readSaved() {
    const key=map(), own=selection();if(!uuid.test(key))throw Error('select_report');
    const fresh=await api(base(key)+'/snapshot');serverAttempt(fresh,key);
    if(unknown&&!pending&&attempt){
      const original=await api(base(attempt.key)+'/status?attempt='+attempt.id);
      if(original.terminal===true){attempt.terminal=true;rememberAttempt();
        if(original.state==='SAVED_GENERATED_REPORT'&&attempt.key===key){await adoptSaved(original.report_revision,key);return;}
        unknown=false;
      }
    }
    const requested=Number($('reportVersions')?.value || '0');
    if(!Number.isSafeInteger(requested)||requested<0)throw Error('select_revision');
    // A failed/unknown write is recovered only by the exact next saved Rn,
    // matching prose and actor. Never discard a draft after a mere resolved GET.
    const revision=unknown&&pending?pending.expected_binding.report_revision+1:requested;
    if(unknown&&pending&&requested!==revision)throw Error('select_saved_next_revision');
    const value=revision?await api(base(key)+'/saved?revision='+revision+'&lang='+language()):null;
    if(own!==selection()||stopped)throw Error('changed');
    if(unknown&&pending) {
      if(!value||value.report_revision!==revision||value.current!==true||value.text_origin!=='operator_edited_generated_text'
        ||value.actor_declaration!==pending.actor||stable(value.text?.regions)!==stable(pending.text.regions))throw Error('unknown_unresolved');
    } else if(dirty) {
      message.textContent=t('pending');return; // Existing drafts remain until explicitly saved, even on manual reads.
    }
    snapshot=fresh;context=own;loaded=value?.text||null;

    if(loaded){renderText(loaded);for(const area of editor.querySelectorAll('textarea'))area.readOnly=requested!==fresh.binding.report_revision;}else editor.replaceChildren();
    saved.innerHTML=value?.html||''; // Server returns code-escaped generated fragment, never model HTML.
    if(unknown&&pending){unknown=false;pending=null;dirty=false;message.textContent=t('saved');}
    else{dirty=false;message.textContent=t(unknown?'unknown':'ready');}
  }
  panel.addEventListener('input',event=>{if(!box.contains(event.target)&&event.target.matches?.('textarea,input,select')
    &&!['history','reportVersions','bundleVersions'].includes(event.target.id)){otherDraft=true;labels();}},true);
  async function control(fn){
    if(controlBusy||stopped)return;controlBusy=true;labels();
    try{await fn();}catch{message.textContent=t('unknown');}finally{controlBusy=false;labels();}
  }
  async function adoptSaved(revision,key,expectedText=null,expectedActor=null){
    if(adoption)return adoption;
    adoption=(async()=>{
      if(otherDraft||stopped||!Number.isSafeInteger(revision)||revision<1||map()!==key||typeof originalReport!=='function')throw Error('keep_original_draft');
      // This existing checked handler only GETs original report/history. A
      // resolved handler is NOT proof: check exact option/selected scope below.
      await originalReport.call($('report'));
      if(map()!==key||stopped)throw Error('changed');
      const versions=$('reportVersions');
      if(!versions||![...versions.options].some(o=>o.value===String(revision)))throw Error('new_Rn_not_read');
      if(versions.value!==String(revision)){
        versions.value=String(revision);
        if(typeof versions.onchange!=='function')throw Error('no_checked_history_reader');
        await versions.onchange.call(versions);
      }
      if(versions.value!==String(revision)||!($('reportScope')?.textContent||'').includes(' · R'+revision+' ·'))throw Error('exact_Rn_not_selected');
      const value=await api(base(key)+'/saved?revision='+revision+'&lang='+language());
      const fresh=await api(base(key)+'/snapshot');
      if(map()!==key||versions.value!==String(revision)||value.report_revision!==revision||value.current!==true
        ||fresh.binding.report_revision!==revision||!value.text||stopped)throw Error('saved_Rn_changed');
      if(expectedText&&(value.text_origin!=='operator_edited_generated_text'||value.actor_declaration!==expectedActor
        ||stable(value.text.regions)!==stable(expectedText.regions)))throw Error('edit_readback_mismatch');
      serverAttempt(fresh,key);snapshot=fresh;context=selection();loaded=value.text;renderText(loaded);saved.innerHTML=value.html||'';
      dirty=false;unknown=false;pending=null;message.textContent=t('saved');
    })();
    labels();try{return await adoption;}finally{adoption=null;labels();}
  }
  read.onclick=()=>action(async()=>{
    if(unknown&&pending){await adoptSaved(pending.expected_binding.report_revision+1,map(),pending.text,pending.actor);return;}
    if(unknown&&attempt){const value=await api(base(attempt.key)+'/status?attempt='+attempt.id);
      if(value.state==='SAVED_GENERATED_REPORT'){await adoptSaved(value.report_revision,attempt.key);return;}}
    await readSaved();
  });
  generate.onclick=()=>action(async()=>{
    if(!bound()||dirty||unknown||attempt||otherDraft||snapshot?.generation_enabled!==true)throw Error('not_current');
    const own=selection(),key=map(), fresh=await api(base(key)+'/snapshot');
    if(own!==selection()||stable(fresh.binding)!==stable(snapshot.binding)||fresh.binding.report_revision!==Number($('reportVersions')?.value||'0'))throw Error('changed');
    serverAttempt(fresh,key);if(attempt||fresh.operation_active===true)throw Error('original_binding_already_claimed');
    attempt={id:crypto.randomUUID(),key,selection:own,scope:operationScope,once_key:fresh.binding_once_key,terminal:false};cancelSent=false;rememberAttempt();
    message.textContent=t('busy');labels();
    try {
      const value=await api(base(key)+'/generate','POST',{expected_binding:fresh.binding,idempotency_key:attempt.id});
      if(value.original_attempt&&value.original_attempt!==attempt.id){
        if(!uuid.test(value.original_attempt))throw Error('original_request_changed');
        attempt.id=value.original_attempt;rememberAttempt();
      }
      if(value.terminal===true){attempt.terminal=true;rememberAttempt();}
      if(value.state==='SAVED_GENERATED_REPORT')await adoptSaved(value.report_revision,key);
      else if(value.terminal!==true)unknown=true;
      else message.textContent=t('failed');
    }catch{unknown=true;throw Error('generation_unknown');}
  });
  status.onclick=()=>control(async()=>{
    const value=await api(base(attempt.key)+'/status?attempt='+attempt.id);
    if(value.terminal===true){
      attempt.terminal=true;rememberAttempt();
      if(value.state==='SAVED_GENERATED_REPORT'&&map()===attempt.key)await adoptSaved(value.report_revision,attempt.key);
      else{unknown=false;message.textContent=t(value.state==='SAVED_GENERATED_REPORT'?'saved':'failed');}
    }else{unknown=true;attempt.terminal=false;rememberAttempt();message.textContent=t('busy');}
  });
  cancel.onclick=()=>control(async()=>{
    if(cancelSent)return;cancelSent=true;labels();
    await api(base(attempt.key)+'/cancel','POST',{idempotency_key:attempt.id});message.textContent=t('busy');
  });
  save.onclick=()=>action(async()=>{
    if(!bound()||!dirty||unknown||!author.value.trim())throw Error('edit_not_ready');
    pending={expected_binding:structuredClone(snapshot.binding),text:draft(),actor:author.value.trim()};
    try {
      const value=await api(base(map())+'/text','PUT',pending);
      if(value.state!=='SAVED_GENERATED_REPORT'||value.report_revision!==pending.expected_binding.report_revision+1)throw Error('unknown');
      unknown=true;await adoptSaved(value.report_revision,map(),pending.text,pending.actor); // Exact original GET refresh + readback; no PUT retry.
    }catch{unknown=true;throw Error('edit_unknown');}
  });
  for(const id of ['history','reportVersions','bundleVersions'])$(id)?.addEventListener('change',()=>{
    if(dirty||unknown){message.textContent=t('changed');labels();return;}
    snapshot=null;loaded=null;context='';editor.replaceChildren();saved.replaceChildren();labels();
  });
  $('lang')?.addEventListener('change',()=>{labels();if(!dirty&&!unknown&&context)action(readSaved);});
  window.addEventListener('beforeunload',event=>{if(dirty||unknown){event.preventDefault();event.returnValue='';}});
  window.addEventListener('pagehide',()=>{stopped=true;});
  const style=node('style');style.textContent='#productCodexReportEditor textarea{display:block;min-height:70px;width:100%;box-sizing:border-box}@media print{#productCodexReportEditor{display:none}}';
  box.id='productCodexReportEditor';document.head.append(style);labels();
})();
