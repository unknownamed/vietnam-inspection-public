/* Optional atomic R01/R02 operator records. No model/ROI/claim/worker endpoint is called. */
(() => {
  'use strict';
  if (window.__operatorR01V1 || window.__operatorR01V2 || window.__operatorR01V3 || window.__operatorR01R02V1) return;
  window.__operatorR01R02V1 = true;
  const $ = id => document.getElementById(id);
  const photo = document.querySelector('main[data-photo]')?.dataset.photo;
  const panel = $('reportPanel'), notesBox = $('reportNotes'), save = $('saveReport');
  if (!/^[a-f0-9-]{36}$/.test(photo || '') || !panel || !notesBox || !save || !$('report')) return;
  const base = '/api/operator-multi-roi/' + photo;
  const lex = {
    ko: {
      title: '관찰 근거 기록', add: '색이 다른 자국의 확인 기록 포함',
      actual: '작업자 관찰', test: '기능 검증용으로 선언한 관찰 · 실물 상태나 세정 수행·승인을 뜻하지 않음',
      role: '기록의 용도', actor: '관찰 기록 작업자', procedure: '이 표면의 승인 세정 절차명 · 작업자 진술',
      status: '닦기 전후 확인', not_performed: '아직 수행하지 않음', removed: '자국이 제거됨 · 작업자 확인',
      remained: '자국이 남음 · 작업자 확인', inconclusive: '구별하지 못함 · 작업자 기록',
      remove: '저장된 이 부위의 관찰을 다음 차수에서 제외', save: '의견·관찰 새 차수 저장',
      reload_known: '보고서 다시 읽기', reload: '저장 차수 다시 읽기', loading: '저장된 기록을 읽고 있습니다.',
      readfailed: '저장 차수를 확인하지 못했습니다. 입력한 초안은 유지됩니다. 다시 읽어 확인하십시오.',
      ready: '기존 관찰은 작성자·기록 시각을 유지합니다. 새로 입력하거나 제외한 항목만 바뀝니다.',
      unknown: '저장 응답을 확인하지 못했습니다. 같은 요청을 반복하지 말고 저장 차수를 다시 읽으십시오.',
      conflict: '사진·부위·보고서 차수가 바뀌었습니다. 다시 읽고 확인하십시오.',
      invalid: '관찰 작업자와 승인 절차를 입력하고 확인 상태를 선택하십시오.',
      saved: '새 차수를 저장했습니다.', dirty: '수정한 관찰을 새 차수로 저장한 뒤 인쇄하십시오.',
      source: '관찰과 확인 절차의 원문', locked: '과거 기록은 재열람만 가능합니다.',
    },
    vi: {
      title: 'Ghi nhận quan sát và căn cứ', add: 'Kèm ghi nhận kiểm tra vết khác màu',
      actual: 'Quan sát của người vận hành', test: 'Quan sát khai báo để kiểm tra chức năng · không xác nhận tình trạng, việc làm sạch hay phê duyệt thực tế',
      role: 'Mục đích ghi nhận', actor: 'Người ghi quan sát', procedure: 'Tên quy trình làm sạch được phê duyệt cho bề mặt này · do người vận hành nêu',
      status: 'Kiểm tra trước và sau khi lau', not_performed: 'Chưa thực hiện', removed: 'Vết đã hết · người vận hành xác nhận',
      remained: 'Vết còn lại · người vận hành xác nhận', inconclusive: 'Chưa phân biệt được · người vận hành ghi',
      remove: 'Không đưa quan sát đã lưu của vùng này vào phiên bản tiếp theo', save: 'Lưu ý kiến và quan sát thành phiên bản mới',
      reload_known: 'Đọc lại báo cáo', reload: 'Đọc lại phiên bản đã lưu', loading: 'Đang đọc nội dung đã lưu.',
      readfailed: 'Chưa xác nhận được phiên bản đã lưu. Nội dung đang nhập được giữ lại. Hãy đọc lại để kiểm tra.',
      ready: 'Quan sát cũ giữ nguyên người ghi và thời điểm. Chỉ thay đổi nội dung mới hoặc mục được loại bỏ.',
      unknown: 'Chưa xác nhận được phản hồi lưu. Không gửi lại cùng yêu cầu; hãy đọc lại phiên bản đã lưu.',
      conflict: 'Ảnh, vùng hoặc phiên bản báo cáo đã thay đổi. Đọc lại và kiểm tra.',
      invalid: 'Nhập người ghi, quy trình được phê duyệt và chọn trạng thái kiểm tra.',
      saved: 'Đã lưu phiên bản mới.', dirty: 'Lưu quan sát thành phiên bản mới trước khi in.',
      source: 'Nguồn về quan sát và quy trình kiểm tra', locked: 'Chỉ đọc lại phiên bản cũ.',
    },
  };
  const language = () => $('lang')?.value === 'vi' ? 'vi' : 'ko';
  const t = key => lex[language()][key];
  const section = document.createElement('section'); section.id = 'operatorR01EditorV1';
  const savedBox = document.createElement('section'); savedBox.id = 'operatorR01SavedV1';
  const stateLine = document.createElement('p'); stateLine.id = 'operatorR01StatusV1'; stateLine.setAttribute('role', 'status');
  const retryRead = document.createElement('button'); retryRead.type = 'button'; retryRead.textContent = t('reload_known'); retryRead.disabled = false;
  notesBox.after(section, savedBox, stateLine, retryRead);
  const style = document.createElement('style');
  style.textContent = '#operatorR01EditorV1 fieldset{margin:12px 0;padding:12px;border:1px solid #ccc}#operatorR01EditorV1 label{display:block;margin:8px 0}#operatorR01EditorV1 input:not([type=checkbox]),#operatorR01EditorV1 textarea,#operatorR01EditorV1 select{display:block;box-sizing:border-box;min-height:44px;width:100%}#operatorR01EditorV1 input[type=checkbox]{min-width:24px;min-height:24px;vertical-align:middle}#operatorR01EditorV1 a{display:inline-block;min-height:40px}#operatorR01SavedV1 .operator-r01-observation,#operatorR01SavedV1 .operator-r02-observation{margin-top:3mm;break-inside:avoid}#operatorR01SavedV1 footer{font-size:.85em}@media print{#operatorR01EditorV1,#operatorR01StatusV1,#operatorR01StatusV1+button{display:none!important}#operatorR01SavedV1{display:block!important}#operatorR01SavedV1 h3{font-size:10pt}#operatorR01SavedV1 h4,#operatorR01SavedV1 p,#operatorR01SavedV1 footer{font-size:9pt;line-height:1.3;margin:1mm 0}#operatorR01SavedV1 .operator-r01-test-context{font-size:9pt;line-height:1.3}}';
  document.head.append(style);
  let snapshot = null, keySeen = '', generation = 0, inFlight = false, reading = false;
  let scheduled = false, stopped = false, unknown = false, dirty = false, draftKey = '', recovering = false;
  const drafts = new Map(), r02Drafts = new Map();
  let pendingSave = null, pendingBasis = null;
  const originalReport = $('report').onclick;

  function currentView() {
    if (panel.hidden || !snapshot) return false;
    const rev = $('reportVersions')?.value || '0';
    return $('history')?.value === snapshot.mapping.mapping_id && rev === String(snapshot.operator_report.revision)
      && ($('reportScope')?.textContent || '').includes('ROI v' + snapshot.mapping.bundle_revision + ' · R' + rev + ' ·');
  }
  function viewKey() {
    if (panel.hidden || !$('history')?.value) return '';
    return [$('history').value, $('reportVersions')?.value || '0', language(), $('reportScope')?.textContent || ''].join('|');
  }
  function boundKey() {
    return [$('history')?.value || '', $('reportVersions')?.value || '0', $('bundleVersions')?.value || ''].join('|');
  }
  function signal(key) { stateLine.textContent = t(key); }
  function invalidate(keepDraft = false) {
    ++generation; snapshot = null;
    if (!keepDraft) { drafts.clear(); r02Drafts.clear(); pendingSave = null; pendingBasis = null; dirty = false; unknown = false; draftKey = ''; }
    section.replaceChildren(); savedBox.replaceChildren(); save.disabled = true;
  }
  function changed() { dirty = true; $('print').disabled = true; signal('dirty'); }
  function notesChanged() {
    return !!snapshot && [...notesBox.querySelectorAll('textarea[data-region][data-field]')].some(input =>
      input.value !== (snapshot.operator_report.regions[input.dataset.region]?.[input.dataset.field] || ''));
  }
  function printBlocked() { return reading || recovering || inFlight || unknown || dirty || !snapshot || !currentView() || notesChanged(); }
  function node(tag, text) { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; return n; }
  function labelled(text, input) { const label = node('label', text); label.append(input); return label; }
  function option(value, text) { const n = node('option', text); n.value = value; return n; }

  function render() {
    section.replaceChildren(); retryRead.textContent = t(unknown ? 'reload' : 'reload_known'); save.textContent = t('save');
    retryRead.disabled = inFlight || reading || recovering || (!unknown && !!pendingSave) || (unknown && !snapshot);
    if (!snapshot || !currentView()) return;
    section.append(node('h3', t('title')));
    const editable = snapshot.current === true && snapshot.operator_report.revision === (snapshot.operator_report_history[0] || 0);
    const blocked = !editable || inFlight || recovering || unknown;
    for (const region of snapshot.mapping.regions) {
      const prior = snapshot.evidence?.entries?.[region.region_id];
      let value = drafts.get(region.region_id);
      if (!value) {
        value = {include: !!prior, remove: false, touched: false,
          role: prior?.context_role || '', status: prior?.record.physical_check || '',
          procedure: prior?.record.approved_procedure_reference || '', actor: prior?.record.actor || ''};
        drafts.set(region.region_id, value);
      }
      const field = document.createElement('fieldset'); field.disabled = blocked;
      field.append(node('legend', region.number + '. ' + region.name));
      const include = document.createElement('input'); include.type = 'checkbox'; include.checked = value.include;
      include.addEventListener('change', () => {
        value.include = include.checked; value.remove = !!prior && !include.checked; value.touched = true; changed(); render();
      });
      field.append(labelled(t('add'), include));
      if (value.include) {
        const role = document.createElement('select'); role.append(option('', '—'), option('operator_observation', t('actual')),
          option('declared_functional_test', t('test'))); role.value = value.role;
        const status = document.createElement('select'); status.append(option('', '—'));
        for (const code of ['not_performed', 'removed', 'remained', 'inconclusive']) status.append(option(code, t(code)));
        status.value = value.status;
        const procedure = document.createElement('input'); procedure.maxLength = 240; procedure.value = value.procedure;
        const actor = document.createElement('input'); actor.maxLength = 80; actor.value = value.actor; actor.autocomplete = 'name';
        const capture = () => {
          value.role = role.value; value.status = status.value; value.procedure = procedure.value; value.actor = actor.value;
          if (value.role === 'declared_functional_test') { value.status = 'not_performed'; status.value = value.status; }
          status.disabled = value.role === 'declared_functional_test'; value.touched = true; changed();
        };
        for (const input of [role, status, procedure, actor]) input.addEventListener('change', capture);
        for (const input of [procedure, actor]) input.addEventListener('input', capture);
        status.disabled = value.role === 'declared_functional_test';
        field.append(labelled(t('role'), role), labelled(t('status'), status),
          labelled(t('procedure'), procedure), labelled(t('actor'), actor));
      } else if (value.remove) field.append(node('p', t('remove')));
      section.append(field);
    }
    renderR02(blocked);
    const source = node('a', t('source')); source.href = 'https://arxiv.org/html/2502.05761v1'; source.target = '_blank'; source.rel = 'noopener';
    section.append(source);
    save.disabled = blocked; // Saving general notes also uses this atomic endpoint.
    $('print').disabled = printBlocked();
    if (!editable) signal('locked'); else if (!dirty && !unknown && !inFlight) signal('ready');
  }

  const r02Text = {
    ko: {title:'작업자 관찰 · 긁힘·마모 검토', component:'검출 부위',
      include:'이 검출 부위의 긁힘·마모 관찰을 기록', role:'관찰의 용도',
      observation:'직접 확인한 선 모양·마모 자국', actor:'관찰 기록자',
      candidate:'일반 접촉 마찰을 문헌상 검토 후보로 함께 표시 · 실제 원인 확정 아님',
      known:'실제 접촉체를 별도 확인함 · 사진이나 유형 코드로 추정하지 않음', contact:'확인한 실제 접촉체',
      optical:'저장 보고서에는 비파괴 광학 확인 제안과 출처를 함께 표시합니다.',
      source:'접촉 마찰 검토의 원문', model:'유형 모델 예측: 긁힘·마모 계열',
      test:'기능 검증용 선언 · 실제 물리 점검 수행 아님', actual:'작업자가 확인한 관찰'},
    vi: {title:'Quan sát của người vận hành · xem xét vết xước, mài mòn',component:'Vùng phát hiện',
      include:'Ghi quan sát vết xước hoặc mài mòn tại vùng phát hiện này',role:'Mục đích ghi nhận',
      observation:'Vết dạng đường hoặc mài mòn đã trực tiếp quan sát',actor:'Người ghi quan sát',
      candidate:'Hiển thị ma sát tiếp xúc như khả năng theo tài liệu · không xác nhận nguyên nhân thực tế',
      known:'Đã xác nhận riêng vật thực sự tiếp xúc · không suy ra từ ảnh hoặc mã loại',contact:'Vật tiếp xúc thực tế đã xác nhận',
      optical:'Báo cáo đã lưu kèm đề xuất kiểm tra quang học không phá hủy và nguồn.',
      source:'Tài liệu gốc về xem xét ma sát tiếp xúc',model:'Dự đoán loại của mô hình: nhóm vết xước, mài mòn',
      test:'Khai báo cho kiểm tra chức năng · không phải kiểm tra vật lý thực tế',actual:'Quan sát do người vận hành xác nhận'}
  };
  const rt = key => r02Text[language()][key];
  function renderR02(blocked) {
    const eligible = snapshot.r02_eligible_components || {};
    const regions = snapshot.mapping.regions.filter(r => (eligible[r.region_id] || []).length);
    if (!regions.length) return;
    section.append(node('h3',rt('title')));
    for (const region of regions) for (const number of eligible[region.region_id]) {
      const key = region.region_id+':'+number, prior = snapshot.r02?.entries?.[key];
      let value = r02Drafts.get(key);
      if (!value) {
        const record = prior?.record;
        value = {region:region.region_id,number,include:!!prior,remove:false,touched:false,
          role:prior?.context_role || '', observation:record?.observation || '',actor:record?.actor || '',
          candidate:record?.include_literature_candidate || false,
          known:record?.actual_contact_object_identified || false,contact:record?.contact_object || ''};
        r02Drafts.set(key,value);
      }
      const field = document.createElement('fieldset');field.disabled=blocked;
      field.append(node('legend',region.number+'. '+region.name+' · '+rt('component')+' '+number));
      field.append(node('p',rt('model')));
      const include=document.createElement('input');include.type='checkbox';include.checked=value.include;
      include.addEventListener('change',()=>{value.include=include.checked;value.remove=!!prior&&!include.checked;
        value.touched=true;changed();render();});
      field.append(labelled(rt('include'),include));
      if (value.include) {
        const role=document.createElement('select');role.append(option('','—'),
          option('operator_observation',rt('actual')),option('declared_functional_test',rt('test')));role.value=value.role;
        const observation=document.createElement('textarea');observation.maxLength=2000;observation.value=value.observation;
        const actor=document.createElement('input');actor.maxLength=80;actor.value=value.actor;
        const candidate=document.createElement('input');candidate.type='checkbox';candidate.checked=value.candidate;
        const known=document.createElement('input');known.type='checkbox';known.checked=value.known;
        const contact=document.createElement('input');contact.maxLength=160;contact.value=value.contact;
        const capture=()=>{value.role=role.value;value.observation=observation.value;value.actor=actor.value;
          value.candidate=candidate.checked;value.known=known.checked;value.contact=contact.value;
          if(value.role==='declared_functional_test'){value.known=false;known.checked=false;value.contact='';contact.value='';}
          known.disabled=value.role==='declared_functional_test';contact.disabled=!value.known;
          value.touched=true;changed();};
        known.disabled=value.role==='declared_functional_test';contact.disabled=!value.known;
        for(const input of[role,observation,actor,candidate,known,contact])input.addEventListener('change',capture);
        for(const input of[observation,actor,contact])input.addEventListener('input',capture);
        field.append(labelled(rt('role'),role),labelled(rt('observation'),observation),labelled(rt('actor'),actor),
          labelled(rt('candidate'),candidate),labelled(rt('known'),known),labelled(rt('contact'),contact),node('p',rt('optical')));
      }
      section.append(field);
    }
    const link=node('a',rt('source'));link.href='https://www.keyence.com/products/microscope/digital-microscope/industries/chemistry/wear-test.jsp';
    link.target='_blank';link.rel='noopener';section.append(link);
  }

  async function load() {
    const key = viewKey(); if (!key || reading || stopped || unknown) return;
    const own = ++generation; keySeen = key; reading = true; $('print').disabled = true; signal('loading');
    const map = $('history').value, revision = $('reportVersions')?.value || '0', lang = language();
    try {
      const response = await fetch(base + '/r01-report/' + map + '?' + new URLSearchParams({report_revision: revision, lang}), {cache: 'no-store'});
      if (!response.ok) throw Error('unavailable');
      const value = await response.json();
      if (own !== generation || viewKey() !== key || stopped) return;
      if (value.mapping?.mapping_id !== map || value.mapping.photo_id !== photo ||
          value.operator_report?.revision !== Number(revision)) throw Error('binding');
      const keepDraft = draftKey === boundKey() && (dirty || unknown);
      snapshot = value;
      if (!keepDraft) { drafts.clear(); r02Drafts.clear(); dirty = false; unknown = false; }
      draftKey = boundKey();
      savedBox.innerHTML = value.html; render();
    } catch (_) {
      if (own === generation) { snapshot = null; section.replaceChildren(); savedBox.replaceChildren(); save.disabled = true; render(); signal('conflict'); }
    } finally {
      reading = false;
      if (!stopped) render();
      if (snapshot && currentView() && !stopped) $('print').disabled = printBlocked();
      if (viewKey() && viewKey() !== keySeen) schedule();
    }
  }
  function schedule() {
    if (scheduled || stopped || recovering) return; scheduled = true;
    queueMicrotask(() => {
      scheduled = false; if (recovering) return; const key = viewKey();
      if (unknown) { render(); return; } // Only the verified explicit read may resolve unknown.
      if (!key) { if (snapshot) invalidate(); return; }
      if (key !== keySeen) { invalidate(draftKey === boundKey() && (dirty || unknown)); load(); }
      else if (snapshot && currentView()) {
        const baseBusy = !!notesBox.querySelector('textarea[disabled]');
        const blocked = inFlight || recovering || unknown || baseBusy || snapshot.current !== true ||
          snapshot.operator_report.revision !== (snapshot.operator_report_history[0] || 0);
        if (save.disabled !== blocked) save.disabled = blocked;
        const blockPrint = printBlocked();
        if ($('print').disabled !== blockPrint) $('print').disabled = blockPrint;
      }
    });
  }
  function requestBody() {
    const regions = {};
    for (const field of notesBox.querySelectorAll('textarea[data-region][data-field]')) {
      regions[field.dataset.region] ||= {}; regions[field.dataset.region][field.dataset.field] = field.value;
    }
    const updates = {}, removes = [];
    for (const [id, value] of drafts) {
      if (value.remove) { removes.push(id); continue; }
      if (!value.include || !value.touched) continue;
      if (!value.actor.trim() || !value.procedure.trim() || !value.role || !value.status) throw Error('input');
      updates[id] = {context_role: value.role, declaration: {observation: 'color_difference_mark',
        physical_check: value.status, approved_procedure_reference: value.procedure, actor: value.actor}};
    }
    const updates2 = {}, removes2 = [];
    for (const [key,value] of r02Drafts) {
      if(value.remove){removes2.push(key);continue;}
      if(!value.include || !value.touched)continue;
      if(!value.role || !value.observation.trim() || !value.actor.trim() || value.known&&!value.contact.trim())throw Error('input');
      (updates2[value.region] ||= []).push({context_role:value.role,declaration:{component_number:value.number,
        observation_kind:'scratch_or_abrasion_surface_mark',observation:value.observation,actor:value.actor,
        actual_contact_object_identified:value.known,contact_object:value.known?value.contact:null,
        include_literature_candidate:value.candidate}});
    }
    return {expected_report_revision: snapshot.operator_report.revision,
      expected_bundle_revision: snapshot.bundle_revision, expected_context_sha256: snapshot.context_sha256,
      expected_evidence_digest: snapshot.evidence_digest, regions, r01_updates: updates, r01_remove: removes,
      expected_r02_digest:snapshot.r02_digest,r02_updates:updates2,r02_remove:removes2};
  }
  function stable(value) {
    if (Array.isArray(value)) return '[' + value.map(stable).join(',') + ']';
    if (value && typeof value === 'object') return '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + stable(value[k])).join(',') + '}';
    return JSON.stringify(value);
  }
  function matchesPending(value) {
    // A successful GET of the OLD Rn is not recovery of an unknown PUT. Match
    // exact submitted notes/declarations/removals and preserved prior records.
    const body=pendingSave, before=pendingBasis;
    if(!body || !before || value.operator_report?.revision!==body.expected_report_revision+1 ||
       value.context_sha256!==body.expected_context_sha256 || value.bundle_revision!==body.expected_bundle_revision ||
       stable(value.operator_report.regions)!==stable(body.regions))return false;
    const one=value.evidence?.entries || {}, two=value.r02?.entries || {};
    for(const id of body.r01_remove)if(one[id])return false;
    for(const [id,u]of Object.entries(body.r01_updates)) {
      const entry=one[id],r=entry?.record;
      if(!r || entry.context_role!==u.context_role || entry.origin_report_revision!==value.operator_report.revision ||
         !Object.entries(u.declaration).every(([k,v])=>stable(r[k])===stable(v)))return false;
    }
    for(const [id,entry]of Object.entries(before.evidence?.entries || {})) {
      if(body.r01_remove.includes(id) || body.r01_updates[id])continue;
      if(!one[id] || stable(one[id].record)!==stable(entry.record) ||
        one[id].context_role!==entry.context_role || one[id].origin_report_revision!==entry.origin_report_revision)return false;
    }
    const updated=new Set();
    for(const key of body.r02_remove)if(two[key])return false;
    for(const [id,rows]of Object.entries(body.r02_updates))for(const u of rows) {
      const key=id+':'+u.declaration.component_number,entry=two[key],r=entry?.record;updated.add(key);
      if(!r || entry.region_id!==id || entry.context_role!==u.context_role ||
        entry.origin_report_revision!==value.operator_report.revision ||
        r.qualified_component?.component_number!==u.declaration.component_number ||
        !Object.entries(u.declaration).filter(([k])=>k!=='component_number').every(([k,v])=>stable(r[k])===stable(v)))return false;
    }
    for(const [key,entry]of Object.entries(before.r02?.entries || {})) {
      if(body.r02_remove.includes(key) || updated.has(key))continue;
      if(!two[key] || stable(two[key].record)!==stable(entry.record) ||
        two[key].context_role!==entry.context_role || two[key].origin_report_revision!==entry.origin_report_revision)return false;
    }
    return true;
  }

  async function recover() {
    // Both responses must be actual successful reads. The old onclick catches
    // failures internally, so its resolved Promise is never a success signal.
    if (recovering || reading || stopped || !snapshot) return false;
    const own = generation, map = snapshot.mapping.mapping_id, lang = language();
    const before = snapshot;
    const noteDrafts = [...notesBox.querySelectorAll('textarea[data-region][data-field]')].map(n =>
      ({region: n.dataset.region, field: n.dataset.field, value: n.value}));
    recovering = true; unknown = true; render(); signal('loading');
    const stillBound = () => !stopped && own === generation && $('history')?.value === map && language() === lang;
    try {
      const latestResponse = await fetch(base + '/report/' + map, {cache: 'no-store'});
      if (!latestResponse.ok) throw Error('read');
      const latest = await latestResponse.json();
      const revision = latest.operator_report?.revision;
      if (!stillBound() || latest.current !== true || latest.mapping?.mapping_id !== map ||
          latest.mapping.photo_id !== photo || !Number.isInteger(revision) || revision < 1 ||
          latest.operator_report.mapping_id !== map) throw Error('binding');
      const response = await fetch(base + '/r01-report/' + map + '?' + new URLSearchParams({report_revision: revision, lang}), {cache: 'no-store'});
      if (!response.ok) throw Error('read');
      const value = await response.json();
      if (!stillBound() || value.current !== true || value.latest_report_revision !== revision ||
          value.operator_report_history?.[0] !== revision || value.mapping?.mapping_id !== map ||
          value.mapping.photo_id !== photo || stable(value.mapping) !== stable(latest.mapping) ||
          stable(value.operator_report) !== stable(latest.operator_report) ||
          value.context_sha256 !== before.context_sha256 || value.bundle_revision !== before.bundle_revision ||
          value.evidence !== null && (value.evidence.mapping_id !== map || value.evidence.report_revision !== revision) ||
          value.r02 !== null && (value.r02?.mapping_id !== map || value.r02?.report_revision !== revision) ||
          !matchesPending(value)) throw Error('binding');
      await originalReport.call($('report'));
      if (!stillBound() || $('reportVersions')?.value !== String(revision) ||
          !($('reportScope')?.textContent || '').includes('ROI v' + value.mapping.bundle_revision + ' · R' + revision + ' ·') ||
          [...notesBox.querySelectorAll('textarea[data-region][data-field]')].some(n =>
            n.value !== (value.operator_report.regions[n.dataset.region]?.[n.dataset.field] || ''))) throw Error('read');
      snapshot = value; dirty = false; unknown = false; drafts.clear(); r02Drafts.clear(); pendingSave = null; pendingBasis = null;
      draftKey = boundKey(); keySeen = viewKey(); savedBox.innerHTML = value.html;
      return true;
    } catch (_) {
      // Never discard an unresolved save's original or R01 drafts. Restore note
      // values only to this same photo/mapping, never into a different report.
      if ($('history')?.value === map) for (const n of notesBox.querySelectorAll('textarea[data-region][data-field]')) {
        const prior = noteDrafts.find(v => v.region === n.dataset.region && v.field === n.dataset.field);
        if (prior) n.value = prior.value;
      }
      snapshot = before; unknown = true;
      return false;
    } finally {
      recovering = false;
      if (!stopped) { render(); if (unknown) signal('readfailed'); }
    }
  }
  async function saveAll(event) {
    event.preventDefault(); event.stopImmediatePropagation();
    if (inFlight || reading || unknown || !snapshot || !currentView() || snapshot.current !== true) return;
    let body; try { body = requestBody(); } catch (_) { signal('invalid'); return; }
    const own = generation, key = viewKey(), map = snapshot.mapping.mapping_id;
    pendingSave = JSON.parse(JSON.stringify(body)); pendingBasis = JSON.parse(JSON.stringify(snapshot));
    inFlight = true; render(); $('print').disabled = true;
    try {
      const response = await fetch(base + '/r01-report/' + map, {method: 'PUT',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body), cache: 'no-store'});
      if (!response.ok) { unknown = true; signal('unknown'); return; }
      if (own !== generation || key !== viewKey()) { unknown = true; signal('conflict'); return; }
      // Reload through the original report-only GET/DOM handler, never query/map.
      if (await recover()) signal('saved');
    } catch (_) { unknown = true; signal('unknown'); }
    finally { inFlight = false; if (!stopped) { render(); schedule(); } }
  }
  save.addEventListener('click', saveAll, true); // Preserve original handler bytes, intercept in this version only.
  $('print').addEventListener('click', event => {
    if (printBlocked()) { event.preventDefault(); event.stopImmediatePropagation(); signal(reading ? 'loading' : 'dirty'); }
  }, true);
  retryRead.addEventListener('click', async () => {
    if (inFlight || reading || recovering || stopped) return;
    if (unknown) {
      // Unknown PUT: exact submitted next-Rn readback only; never resend PUT.
      await recover(); return;
    }
    if (pendingSave) return;
    // Initial/known read failure: retry only the selected report GET. This path
    // creates no unknown-save lock, no model/ROI call and no automatic retry.
    keySeen = ''; await load(); if (!stopped) render();
  });
  const observer = new MutationObserver(rows => {
    if (!rows.some(row => !section.contains(row.target) && row.target !== section &&
        !savedBox.contains(row.target) && row.target !== savedBox && row.target !== stateLine && row.target !== retryRead)) return;
    schedule();
  });
  observer.observe(panel, {subtree: true, childList: true, attributes: true, attributeFilter: ['hidden', 'disabled']});
  $('lang')?.addEventListener('change', () => {
    // Keep edited coded values across language changes in the same saved Rn.
    keySeen = ''; schedule();
    // No save/translation of free text is performed by language selection.
    if (dirty) signal('dirty');
  });
  for (const id of ['history', 'bundleVersions', 'regions', 'overlay', 'x', 'y', 'w', 'h', 'regionName']) {
    const changedView = () => { if (recovering || unknown) { ++generation; savedBox.replaceChildren(); render(); return; } keySeen = ''; invalidate(); schedule(); };
    $(id)?.addEventListener('change', changedView); $(id)?.addEventListener('input', changedView);
    if (id === 'overlay') $(id)?.addEventListener('pointerdown', changedView);
  }
  window.addEventListener('beforeunload', event => { if (dirty || unknown) { event.preventDefault(); event.returnValue = ''; } });
  window.addEventListener('pagehide', () => { stopped = true; ++generation; observer.disconnect(); });
  schedule();
})();
