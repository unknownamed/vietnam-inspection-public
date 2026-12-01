/* Registration and native reference review only. No model/query/preload calls.
 * Single flight, no automatic retries. All server diagnostics stay off screen. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const words = {
    ko: {
      brand:'품질검사',language:'언어',title:'검사 사진 등록',intro:'품목과 사진을 등록하고 기준 버전과 검사 영역을 확인하세요.',
      step1:'1. 품목 · 사진',product:'검사 품목',chooseProduct:'품목 선택',currentProduct:'검사 품목',changeProduct:'품목 변경',productAMF:'알루미늄 프레임',productANMF:'알루미늄 프레임 · 신규형',view:'촬영면',front:'정면',process:'공정 (선택)',operator:'등록 작업자 (선택)',
      capture:'검사할 품목의 원본 PNG 사진을 선택하세요.',photo:'사진 파일',upload:'사진 등록',
      photos:'등록 사진 · 선택 기준',original:'현재 등록 사진',recover:'등록 사진의 상태 확인 · 계속',step2:'2. 기존 기준 버전 선택',customer:'거래처',actor:'검토 · 확정 작업자',loadReferences:'기존 기준 조회',reference:'기준명 · 버전',selectReference:'이 기준 버전 선택',
      selectionNote:'기준을 선택하면 현재 사진의 영역과 확정이 초기화됩니다. 현재 사진에서 영역을 직접 저장하고 확정하세요.',step3:'3. 원 검사 · 사진 전체 영역 검토',roiNote:'원 검사는 정면 원본 사진 전체를 한 영역으로 사용합니다. 영역 이름과 전체 범위를 저장한 뒤 별도로 확정하세요. 여러 부위의 ROI는 다음 부위별 화면에서 지정합니다.',fullframe:'사진 전체를 검사 영역으로 지정',saveRegions:'현재 사진의 영역 저장',confirm:'검사 영역 명시적 확정',continue:'부위별 ROI · 검사 화면으로 이동',
      pick:'품목과 원본 PNG 사진을 선택하세요.',busy:'처리 중입니다.',uploaded:'사진을 등록했습니다. 거래처와 검토 작업자를 입력하고 기존 기준을 조회하세요.',metadataFailure:'사진은 등록되었습니다. 같은 사진을 다시 등록하지 말고 “등록 사진의 상태 확인 · 계속”을 누르세요.',uploadUnknown:'등록 결과를 확인하지 못했습니다. 같은 사진을 다시 전송하지 마세요. 기존 검사 이력에서 등록 여부를 확인하세요.',
      failed:'요청을 완료하지 못했습니다. 등록 사진의 상태를 확인한 뒤 계속하세요.',invalid:'입력과 사진 조건을 확인하세요. 기존 사진이 등록되어 있으면 상태 확인으로 계속하세요.',conflict:'다른 변경이 감지되었습니다. 등록 사진의 상태를 확인하고 최신 영역을 검토하세요.',adviceFailure:'사진을 등록했습니다. 촬영 안내를 불러오지 못했습니다. 원본 사진을 직접 확인하고 기준 선택을 계속할 수 있습니다.',
      required:'거래처와 검토 작업자를 입력하세요.',noReferences:'이 거래처·품목·정면에 저장된 기준이 없습니다. 거래처를 확인하세요.',pickReference:'기준 버전 선택',referenceLoaded:'기존 기준을 조회했습니다. 이름과 버전을 확인하고 선택하세요.',selected:'기준을 선택했습니다. 현재 사진의 검사 영역을 직접 지정하고 저장하세요.',saved:'영역을 저장했습니다. 현재 사진의 범위를 검토한 뒤 명시적으로 확정하세요.',confirmed:'검사 영역을 확정했습니다. 부위별 ROI · 검사 화면으로 이동할 수 있습니다.',
      name:'영역 이름',x:'X',y:'Y',width:'너비',height:'높이',remove:'영역 삭제',region:'검사 부위',whole:'사진 전체',badRegions:'영역 이름을 입력하고 정면 원본 사진 전체를 한 영역으로 지정하세요.',development:'개발용 기준',permitted:'허용 범위',source:'사진 출처',dirty:'영역이 변경되었습니다. 저장 후 다시 확정하세요.'
    },
    vi: {
      brand:'KIỂM TRA CHẤT LƯỢNG',language:'Ngôn ngữ',title:'Đăng ký ảnh kiểm tra',intro:'Đăng ký sản phẩm và ảnh, sau đó kiểm tra phiên bản tham chiếu và vùng kiểm tra.',
      step1:'1. Sản phẩm · Ảnh',product:'Sản phẩm kiểm tra',chooseProduct:'Chọn sản phẩm',currentProduct:'Sản phẩm kiểm tra',changeProduct:'Đổi sản phẩm',productAMF:'Khung nhôm',productANMF:'Khung nhôm · mẫu mới',view:'Hướng chụp',front:'Mặt trước',process:'Công đoạn (tùy chọn)',operator:'Người đăng ký (tùy chọn)',
      capture:'Chọn ảnh PNG gốc của sản phẩm cần kiểm tra.',photo:'Tệp ảnh',upload:'Đăng ký ảnh',photos:'Ảnh đã đăng ký · Tham chiếu đã chọn',original:'Ảnh hiện tại đã đăng ký',recover:'Kiểm tra trạng thái ảnh · Tiếp tục',
      step2:'2. Chọn phiên bản tham chiếu hiện có',customer:'Khách hàng',actor:'Người kiểm tra · Xác nhận',loadReferences:'Tìm tham chiếu hiện có',reference:'Tên · Phiên bản tham chiếu',selectReference:'Chọn phiên bản này',selectionNote:'Chọn tham chiếu sẽ xóa vùng và xác nhận của ảnh hiện tại. Hãy chỉ định, lưu và xác nhận vùng trên ảnh hiện tại.',
      step3:'3. Kiểm tra gốc · Xem vùng toàn ảnh',roiNote:'Kiểm tra gốc dùng đúng một vùng bao trọn ảnh gốc mặt trước. Lưu tên và phạm vi toàn ảnh rồi xác nhận riêng. Chỉ định ROI của nhiều bộ phận ở màn hình theo vùng tiếp theo.',fullframe:'Chỉ định toàn bộ ảnh làm vùng kiểm tra',saveRegions:'Lưu vùng cho ảnh hiện tại',confirm:'Xác nhận rõ ràng vùng kiểm tra',continue:'Mở màn hình ROI theo vùng · Kiểm tra',
      pick:'Chọn sản phẩm và ảnh PNG gốc.',busy:'Đang xử lý.',uploaded:'Đã đăng ký ảnh. Nhập khách hàng và người kiểm tra, sau đó tìm tham chiếu hiện có.',metadataFailure:'Ảnh đã được đăng ký. Không đăng ký lại ảnh này. Chọn “Kiểm tra trạng thái ảnh · Tiếp tục”.',uploadUnknown:'Chưa xác định được kết quả đăng ký. Không gửi lại cùng ảnh. Hãy kiểm tra lịch sử kiểm tra để xác nhận ảnh đã đăng ký.',failed:'Không hoàn tất được yêu cầu. Kiểm tra trạng thái ảnh đã đăng ký rồi tiếp tục.',invalid:'Kiểm tra dữ liệu nhập và điều kiện ảnh. Nếu ảnh đã đăng ký, tiếp tục bằng kiểm tra trạng thái.',conflict:'Phát hiện thay đổi khác. Kiểm tra trạng thái ảnh và xem lại vùng mới nhất.',adviceFailure:'Đã đăng ký ảnh nhưng chưa tải được hướng dẫn chụp. Có thể kiểm tra ảnh gốc trực tiếp rồi tiếp tục chọn tham chiếu.',
      required:'Nhập khách hàng và người kiểm tra.',noReferences:'Không có tham chiếu đã lưu cho khách hàng, sản phẩm và mặt trước này. Hãy kiểm tra khách hàng.',pickReference:'Chọn phiên bản tham chiếu',referenceLoaded:'Đã tìm tham chiếu hiện có. Kiểm tra tên và phiên bản trước khi chọn.',selected:'Đã chọn tham chiếu. Chỉ định và lưu vùng kiểm tra trên ảnh hiện tại.',saved:'Đã lưu vùng. Kiểm tra phạm vi trên ảnh hiện tại rồi xác nhận rõ ràng.',confirmed:'Đã xác nhận vùng kiểm tra. Có thể mở màn hình ROI theo vùng · Kiểm tra.',name:'Tên vùng',x:'X',y:'Y',width:'Rộng',height:'Cao',remove:'Xóa vùng',region:'Vùng kiểm tra',whole:'Toàn bộ ảnh',badRegions:'Nhập tên vùng và chỉ định đúng một vùng bao trọn ảnh gốc mặt trước.',development:'Tham chiếu phát triển',permitted:'Phạm vi được phép',source:'Nguồn ảnh',dirty:'Vùng đã thay đổi. Lưu rồi xác nhận lại.'
    }
  };
  Object.assign(words.ko,{
    uploaded:'사진을 등록했습니다. 거래처와 검토 작업자를 입력한 뒤 기존 기준을 선택하거나 새 기준을 등록하세요.',saveRegions:'현재 사진에만 영역 저장',baselineTitle:'4. 새 기준 · 새 기준 버전 저장',
    baselineNote:'현재 사진의 전체 영역을 먼저 저장하세요. 아래 작업은 사진에만 적용하는 영역 저장과 별개입니다. 새 기준 저장은 현장 승인을 의미하지 않으며, 저장 후 적용할 버전을 별도로 선택하고 현재 사진의 영역을 확정해야 합니다.',
    baselineName:'새 기준 · 버전 이름',baselineSource:'사진 출처 (직접 입력)',baselineUse:'허용 사용 범위 (직접 입력)',baselineKind:'기준 분류',chooseKind:'분류 선택',otherKind:'그 외 · 현장 승인 의미 없음',
    saveNewReference:'현재 사진을 새 기준으로 저장',saveReferenceVersion:'선택 기준의 새 버전으로 저장',baselineFields:'거래처·작업자·새 이름·실제 사진 출처·허용 사용 범위·기준 분류를 입력하고 현재 사진의 전체 영역을 먼저 저장하세요.',
    baselineSaved:'새 기준 버전을 저장했습니다. 저장한 버전을 별도로 선택한 뒤 현재 사진의 영역을 저장·확정하세요.',baselineIncomplete:'새 버전 저장에는 선택 기준의 모든 버전 조회가 필요합니다. 현재 목록이 일부만 조회되어 새 버전 저장을 진행할 수 없습니다.',
    baselinePick:'같은 거래처·품목·정면의 기존 기준 버전을 선택하세요.',referenceUnknown:'기준 저장 결과를 확인하지 못했습니다. 같은 저장을 반복하지 마세요. 기존 기준 조회에서 등록 여부를 확인하세요.'
  });
  Object.assign(words.vi,{
    uploaded:'Đã đăng ký ảnh. Nhập khách hàng và người kiểm tra, sau đó chọn tham chiếu hiện có hoặc đăng ký tham chiếu mới.',saveRegions:'Chỉ lưu vùng cho ảnh hiện tại',baselineTitle:'4. Lưu tham chiếu mới · Phiên bản mới',
    baselineNote:'Lưu vùng toàn ảnh hiện tại trước. Thao tác bên dưới tách biệt với lưu vùng chỉ cho ảnh hiện tại. Lưu tham chiếu không có nghĩa là phê duyệt tại nhà máy. Sau khi lưu, chọn riêng phiên bản cần áp dụng rồi lưu và xác nhận vùng trên ảnh hiện tại.',
    baselineName:'Tên tham chiếu · Phiên bản mới',baselineSource:'Nguồn ảnh (nhập trực tiếp)',baselineUse:'Phạm vi sử dụng cho phép (nhập trực tiếp)',baselineKind:'Phân loại tham chiếu',chooseKind:'Chọn phân loại',otherKind:'Khác · Không có nghĩa là phê duyệt tại nhà máy',
    saveNewReference:'Lưu ảnh hiện tại thành tham chiếu mới',saveReferenceVersion:'Lưu phiên bản mới của tham chiếu đã chọn',baselineFields:'Nhập khách hàng, người thực hiện, tên mới, nguồn ảnh thực tế, phạm vi sử dụng và phân loại; lưu vùng toàn ảnh hiện tại trước.',
    baselineSaved:'Đã lưu phiên bản tham chiếu mới. Chọn riêng phiên bản đã lưu, sau đó lưu và xác nhận vùng trên ảnh hiện tại.',baselineIncomplete:'Cần danh sách đầy đủ các phiên bản để lưu phiên bản mới. Danh sách hiện tại chưa đầy đủ nên chưa thể lưu phiên bản mới.',
    baselinePick:'Chọn phiên bản tham chiếu hiện có cho cùng khách hàng, sản phẩm và mặt trước.',referenceUnknown:'Chưa xác định được kết quả lưu tham chiếu. Không lặp lại thao tác lưu. Tìm tham chiếu hiện có để kiểm tra kết quả đăng ký.'
  });
  let generation = 0, busy = false, photo = null, snapshot = null, refs = [], regions = [];
  let dirty = false, uncertain = false, uploadAttempted = false, message = '';
  let advisoryRequested = false;
  let refsComplete = false, referenceSaveUnknown = false, baselineStatus = '';
  const lang = () => $('language').value === 'vi' ? 'vi' : 'ko';
  const t = key => words[lang()][key];
// PRODUCT_CHOICE_V5_BEGIN
  function installProductChoice({select,picker,card,label,change,getText,isBusy,storage}) {
    const key = 'mnc-inspection:team-registration:product-choice:v1';
    const permitted = new Set(['AMF','ANMF']);
    const available = () => [...select.options].map(option=>option.value).filter(value=>permitted.has(value));
    const valid = value => permitted.has(value) && available().includes(value);
    let expanded = true;
    function draw() {
      const current = valid(select.value);
      card.hidden = !current;
      picker.hidden = current && !expanded;
      label.textContent = current ? getText('product'+select.value) : '';
      change.disabled = isBusy();
    }
    function restore() {
      const offered = available();
      if(!valid(select.value)) {
        let remembered = null;
        try { remembered = storage?.getItem(key); } catch(_) {}
        select.value = valid(remembered) ? remembered : offered.length === 1 ? offered[0] : '';
      }
      expanded = !valid(select.value);
      draw(); // Selection hint only: no event, upload, reference or confirmation.
    }
    function chosen() {
      if(isBusy()) return;
      try {
        if(valid(select.value)) storage?.setItem(key,select.value);
        else storage?.removeItem(key);
      } catch(_) { /* Browser storage is optional, not an execution gate. */ }
      expanded = !valid(select.value);
      draw();
    }
    function open() {
      if(isBusy()) return;
      expanded = true; draw(); select.focus();
    }
    change.addEventListener('click',open);
    select.addEventListener('change',chosen);
    return {restore,draw};
  }
// PRODUCT_CHOICE_V5_END
  let productChoiceStorage = null;
  try { productChoiceStorage = window.localStorage; } catch(_) {}
  const productChoice = installProductChoice({select:$('product'),picker:$('productPicker'),
    card:$('productCurrent'),label:$('productDisplayName'),change:$('changeProduct'),
    getText:t,isBusy:()=>busy,storage:productChoiceStorage});
  const advice = window.installProductCaptureAdvisoryV1({getCurrentPhotoKey: () => photo?.id || null, getLanguage: lang});
  const valid = ticket => ticket === generation;
  const path = suffix => `/api/inspections/${encodeURIComponent(photo.id)}${suffix}`;
  function notice(key) { message = key; $('message').textContent = t(key); }
  async function request(url, method = 'GET', body) {
    const options = {method, credentials:'same-origin', cache:'no-store'};
    if (body instanceof FormData) options.body = body;
    else if (body !== undefined) { options.headers = {'Content-Type':'application/json'}; options.body = JSON.stringify(body); }
    const response = await fetch(url, options);
    if (!response.ok) { const error = new Error('request_failed'); error.status = response.status; throw error; }
    return response.status === 204 ? null : response.json();
  }
  function safeError(error) { return error.status === 409 ? 'conflict' : [400,413,415,422].includes(error.status) ? 'invalid' : 'failed'; }
  async function flight(action) {
    if (busy) return;
    busy = true; render();
    const ticket = generation;
    try { await action(ticket); }
    catch (error) { if (valid(ticket)) { uncertain = !!photo; notice(safeError(error)); } }
    finally { busy = false; render(); }
  }
  function reset() {
    generation++; advice.clear(); photo = null; snapshot = null; refs = []; regions = [];
    dirty = false; uncertain = false; advisoryRequested = false; uploadAttempted = false; message = '';
    refsComplete = false; referenceSaveUnknown = false; baselineStatus = '';
    ['baselineName','baselineSource','baselineUse','baselineKind'].forEach(id => { $(id).value = ''; });
    $('photo').removeAttribute('src'); $('referencePhoto').removeAttribute('src');
    $('continue').removeAttribute('href'); renderReferences(); renderRegions(); render();
  }
  function adopt(value) {
    snapshot = value;
    regions = value.workflow.roi.regions.map(region => ({...region}));
    dirty = false; uncertain = false; renderRegions();
  }
  function cas() {
    const workflow = snapshot.workflow;
    return {expected_revision:workflow.inspection_revision,expected_roi_version:workflow.roi.roi_version,
      expected_review_revision:workflow.review.review_revision,actor:$('actor').value.trim()};
  }
  function chosen() { return refs.find(ref => `${ref.reference_id}:${ref.version}` === $('reference').value); }
  function fullNativeFrame() {
    const region = regions[0];
    return !!photo && snapshot?.workflow.roi.view === 'front' && regions.length === 1 &&
      region.x === 0 && region.y === 0 && region.width === photo.width && region.height === photo.height;
  }
  function persistedReferenceSource() {
    const native = snapshot?.inspection_state, saved = snapshot?.workflow.roi.regions;
    return !dirty && fullNativeFrame() && native?.inspection.id === photo.id &&
      native.inspection.part_number === photo.part_number && native.inspection.revision === snapshot.workflow.inspection_revision &&
      native.inspection.image_width === photo.width && native.inspection.image_height === photo.height &&
      saved?.length === 1 && ['id','label','x','y','width','height'].every(key => saved[0][key] === regions[0][key]) &&
      typeof regions[0].label === 'string' && !!regions[0].label.trim();
  }
  function baselineFields() {
    return !!$('customer').value.trim() && !!$('actor').value.trim() && !!$('baselineName').value.trim() &&
      !!$('baselineSource').value.trim() && !!$('baselineUse').value.trim() && ['development','other'].includes($('baselineKind').value);
  }
  function baselineScopeMatches(ref) {
    return ref && ref.scope.customer === $('customer').value.trim() && ref.scope.product === photo?.part_number && ref.scope.view === 'front';
  }
  function baselineContext() {
    return JSON.stringify([photo?.id,$('reference').value,...['customer','actor','baselineName','baselineSource','baselineUse','baselineKind'].map(id => $(id).value)]);
  }
  function humanLabel(value) {
    if (typeof value !== 'string') return '';
    const label = value.trim();
    // Free-form provenance is not a trusted publication label. Omit the whole
    // fragment rather than exposing private coordinates, credentials or IDs.
    const privateValue = /(?:[a-z]:[\\/]|\\\\|file:|(?:^|\s)\/(?:users|home|tmp|var|runtime|mnt|private)\/|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{32,}\b|https?:\/\/|(?:token|password|passwd|secret|authorization|api[_-]?key|credential)\s*[:=]|[?&](?:auth|key|sig|token|password|secret|code)=)/i;
    return privateValue.test(label) || /[\u0000-\u001f\u007f]/.test(label) ? '' : label;
  }
  function previewReference() {
    const ref = chosen(); $('referencePhotoBox').hidden = !ref;
    if (!ref) { $('referencePhoto').removeAttribute('src'); return; }
    const imagePath = `/api/roi-references/${encodeURIComponent(ref.reference_id)}/${ref.version}/photo`;
    if ($('referencePhoto').getAttribute('src') !== imagePath) $('referencePhoto').src = imagePath;
    const name = humanLabel(ref.name);
    $('referencePhoto').alt = name;
    $('referenceName').textContent = [name,`v${ref.version}`].filter(Boolean).join(' · ');
    const provenance = ref.photo_provenance;
    const source = humanLabel(provenance.source), permitted = humanLabel(provenance.permitted_use);
    $('referenceScope').textContent = [humanLabel(ref.scope.customer),ref.scope.product,t('front'),source ? `${t('source')}: ${source}` : '',permitted ? `${t('permitted')}: ${permitted}` : '',provenance.development_reference ? t('development') : ''].filter(Boolean).join(' · ');
  }
  function renderReferences() {
    const selected = $('reference').value;
    $('reference').replaceChildren(new Option(t('pickReference'),''));
    refs.forEach(ref => $('reference').add(new Option([humanLabel(ref.name),`v${ref.version}`].filter(Boolean).join(' · '),`${ref.reference_id}:${ref.version}`)));
    if (refs.some(ref => `${ref.reference_id}:${ref.version}` === selected)) $('reference').value = selected;
    previewReference();
  }
  function renderRegions() {
    const target = $('regions'); target.replaceChildren();
    regions.forEach((region,index) => {
      const row = document.createElement('div'); row.className = 'roi-row';
      function field(key,type) {
        const label = document.createElement('label'); label.append(document.createTextNode(t(key)));
        const input = document.createElement('input'); input.type = type; input.value = region[key === 'name' ? 'label' : key];
        if(type === 'number') { input.min = key === 'width' || key === 'height' ? '1' : '0'; input.step = '1'; }
        else input.maxLength = 64;
        input.disabled = busy; input.addEventListener('input', () => { region[key === 'name' ? 'label' : key] = type === 'number' ? (input.value.trim() === '' ? NaN : Number(input.value)) : input.value; dirty = true; notice('dirty'); render(); });
        label.append(input); return label;
      }
      row.append(field('name','text'));
      const fields = document.createElement('div'); fields.className = 'roi-fields';
      ['x','y','width','height'].forEach(key => fields.append(field(key,'number'))); row.append(fields);
      const remove = document.createElement('button'); remove.type = 'button'; remove.textContent = t('remove'); remove.disabled = busy;
      remove.addEventListener('click', () => { regions.splice(index,1); dirty = true; renderRegions(); notice('dirty'); render(); });
      row.append(remove); target.append(row);
    });
  }
  function render() {
    document.documentElement.lang = lang(); document.title = `M&C · ${t('title')}`;
    document.querySelectorAll('[data-t]').forEach(node => { node.textContent = t(node.dataset.t); });
    $('message').textContent = message ? t(message) : '';
    const workflow = snapshot?.workflow, selected = workflow?.review.reference;
    const selectedMatches = selected && chosen()?.reference_id === selected.reference_id && chosen()?.version === selected.version;
    $('registered').hidden = !photo; $('referenceSection').hidden = !snapshot; $('roiSection').hidden = !snapshot; $('baselineSection').hidden = !snapshot;
    ['file','product','view','process','operator','customer','actor','reference','baselineName','baselineSource','baselineUse','baselineKind'].forEach(id => { $(id).disabled = busy; });
    $('upload').disabled = busy || uploadAttempted || !!photo;
    $('recover').disabled = busy || !photo;
    $('loadReferences').disabled = busy || !snapshot;
    $('selectReference').disabled = busy || uncertain || !chosen() || !snapshot;
    $('fullframe').disabled = busy || uncertain || !snapshot;
    $('saveRegions').disabled = busy || uncertain || !snapshot || (!!selected && !selectedMatches);
    $('confirm').disabled = busy || uncertain || !selectedMatches || dirty || !fullNativeFrame() || !!workflow?.confirmation_current;
    const ready = !busy && !uncertain && !dirty && fullNativeFrame() && !!workflow?.confirmation_current && !!selectedMatches;
    $('continue').hidden = !ready;
    if (ready) $('continue').href = `/operator-multi-roi/${encodeURIComponent(photo.id)}`;
    else $('continue').removeAttribute('href');
    $('regions').querySelectorAll('input,button').forEach(node => { node.disabled = busy || uncertain; });
    const canSaveBaseline = !busy && !uncertain && !referenceSaveUnknown && baselineFields() && persistedReferenceSource();
    $('saveNewReference').disabled = !canSaveBaseline;
    $('saveReferenceVersion').disabled = !canSaveBaseline || !refsComplete || !baselineScopeMatches(chosen());
    $('baselineStatus').textContent = baselineStatus ? t(baselineStatus) : '';
    $('photo').alt = t('original'); previewReference(); productChoice.draw();
  }
  async function metadata(ticket) {
    const state = await request(path('/roi')); if (!valid(ticket)) return false;
    // Read before write also recovers a PUT whose response was lost; never blindly repeat it.
    if (state.inspection.part_number !== photo.part_number || state.roi.view !== 'front' ||
        !Number.isInteger(state.roi.roi_version) || state.roi.roi_version < 0) {
      const error = new Error('registration_context_conflict'); error.status = 409; throw error;
    }
    if (state.roi.roi_version === 0) {
      await request(path('/roi'),'PUT',{expected_revision:state.inspection.revision,expected_roi_version:state.roi.roi_version,view:'front',part_number:photo.part_number,regions:[]});
      if (!valid(ticket)) return false;
    }
    const value = await request(path('/roi-reference-review')); if (!valid(ticket)) return false;
    adopt(value); return true;
  }
  async function advisory(ticket) {
    if (advisoryRequested) return;
    advisoryRequested = true; const adviceTicket = advice.startPhoto(photo.id);
    const workflow = snapshot.workflow;
    const query = new URLSearchParams({revision:String(workflow.inspection_revision),roi_version:String(workflow.roi.roi_version),roi_sha256:workflow.roi.roi_sha256,view:workflow.roi.view,product_key:workflow.roi.product_key});
    try {
      const value = await request(`/api/product-capture-advisory/${encodeURIComponent(photo.id)}?${query}`);
      if(valid(ticket)) {
        if (value?.photo === photo.id) advice.complete(adviceTicket,value);
        else advice.clear();
      }
    }
    catch (_) { if(valid(ticket)) notice('adviceFailure'); }
  }
  $('upload').addEventListener('click', () => flight(async ticket => {
    const file = $('file').files[0], product = $('product').value;
    if (!['AMF','ANMF'].includes(product) || !file || !/\.png$/i.test(file.name)) { notice('pick'); return; }
    uploadAttempted = true; advice.clear(); notice('busy');
    const form = new FormData(); form.append('file',file); form.append('part_number',product);
    form.append('product_family','unspecified'); form.append('material','unspecified');
    form.append('process',$('process').value.trim()); form.append('operator',$('operator').value.trim());
    let value;
    try { value = await request('/api/inspections','POST',form); }
    catch (error) { if(valid(ticket)) notice(error.status && error.status < 500 ? safeError(error) : 'uploadUnknown'); return; }
    if (!valid(ticket)) return;
    photo = {id:value.id,part_number:product,width:value.image_width,height:value.image_height};
    $('photo').src = path('/image'); notice('uploaded');
    try { if(await metadata(ticket)) await advisory(ticket); }
    catch (_) { if(valid(ticket)) { uncertain = true; notice('metadataFailure'); } }
  }));
  $('recover').addEventListener('click', () => flight(async ticket => { advice.clear(); if(await metadata(ticket)) { notice(snapshot.workflow.confirmation_current ? 'confirmed' : 'uploaded'); await advisory(ticket); } }));
  $('loadReferences').addEventListener('click', () => flight(async ticket => {
    advice.clear();
    if (!$('customer').value.trim() || !$('actor').value.trim()) { notice('required'); return; }
    const query = new URLSearchParams({customer:$('customer').value.trim(),product:photo.part_number,view:'front',limit:'200'});
    const result = await request('/api/roi-references?'+query); if(!valid(ticket)) return;
    refs = result.items; refsComplete = Number.isInteger(result.total) && result.total === refs.length;
    renderReferences(); notice(refs.length ? 'referenceLoaded' : 'noReferences');
    if (!refsComplete) baselineStatus = 'baselineIncomplete';
  }));
  async function mutate(endpoint,method,extra,ticket,success) {
    if (!$('actor').value.trim()) { notice('required'); return; }
    const value = await request(path('/roi-reference-review/'+endpoint),method,{...cas(),...extra});
    if(!valid(ticket)) return; adopt(value); notice(success);
  }
  $('selectReference').addEventListener('click', () => flight(async ticket => {
    advice.clear(); const ref = chosen(); if(!ref) return;
    await mutate('select','POST',{reference_id:ref.reference_id,version:ref.version},ticket,'selected');
  }));
  $('fullframe').addEventListener('click', () => {
    regions = [{id:crypto.randomUUID(),label:t('whole'),x:0,y:0,width:photo.width,height:photo.height}];
    dirty = true; renderRegions(); notice('dirty'); render();
  });
  $('saveRegions').addEventListener('click', () => flight(async ticket => {
    if(!fullNativeFrame() || regions.some(r => !r.label.trim() || !['x','y','width','height'].every(k => Number.isInteger(r[k])))) { notice('badRegions'); return; }
    if (snapshot.workflow.review.reference) {
      await mutate('edit','PUT',{regions},ticket,'saved');
    } else {
      if (!$('actor').value.trim()) { notice('required'); return; }
      await request(path('/roi'),'PUT',{expected_revision:snapshot.workflow.inspection_revision,expected_roi_version:snapshot.workflow.roi.roi_version,view:'front',part_number:photo.part_number,regions});
      if(!valid(ticket)) return;
      const value = await request(path('/roi-reference-review')); if(!valid(ticket)) return;
      adopt(value); notice('saved');
    }
  }));
  $('confirm').addEventListener('click', () => flight(ticket => {
    if (dirty || !fullNativeFrame()) { notice('badRegions'); return; }
    return mutate('confirm','POST',{},ticket,'confirmed');
  }));
  async function saveReferenceVersion(newLineage,ticket) {
    if (referenceSaveUnknown || uncertain || !persistedReferenceSource() || !baselineFields()) { notice('baselineFields'); return; }
    const ref = chosen();
    if (!newLineage && !baselineScopeMatches(ref)) { notice('baselinePick'); return; }
    if (!newLineage && !refsComplete) { baselineStatus = 'baselineIncomplete'; return; }
    const body = {source_inspection_id:photo.id,expected_source_revision:snapshot.inspection_state.inspection.revision,
      scope:{customer:$('customer').value.trim(),product:photo.part_number,view:'front'},
      regions:snapshot.workflow.roi.regions.map(region => ({...region})),
      provenance:{source:$('baselineSource').value.trim(),permitted_use:$('baselineUse').value.trim(),development_reference:$('baselineKind').value === 'development'},
      name:$('baselineName').value.trim(),actor:$('actor').value.trim(),expected_latest_version:0};
    if (!newLineage) {
      body.reference_id = ref.reference_id; body.parent_version = ref.version;
      body.expected_latest_version = Math.max(...refs.filter(item => item.reference_id === ref.reference_id).map(item => item.version));
    }
    advice.clear(); const captured = baselineContext();
    let saved;
    try { saved = await request('/api/roi-references','POST',body); }
    catch (_) {
      if(valid(ticket) && captured === baselineContext()) { referenceSaveUnknown = true; baselineStatus = 'referenceUnknown'; notice('referenceUnknown'); }
      return;
    }
    if(!valid(ticket) || captured !== baselineContext()) return;
    // A saved baseline never selects or confirms itself for this photo.
    refs = [...refs.filter(item => item.reference_id !== saved.reference_id || item.version !== saved.version),saved];
    renderReferences(); baselineStatus = 'baselineSaved'; notice('baselineSaved');
  }
  $('saveNewReference').addEventListener('click', () => flight(ticket => saveReferenceVersion(true,ticket)));
  $('saveReferenceVersion').addEventListener('click', () => flight(ticket => saveReferenceVersion(false,ticket)));
  ['file','product','view'].forEach(id => $(id).addEventListener('change', reset));
  $('customer').addEventListener('input', () => { generation++; advice.clear(); refs = []; refsComplete = false; renderReferences(); render(); });
  $('reference').addEventListener('change', () => { generation++; advice.clear(); render(); });
  ['actor','baselineName','baselineSource','baselineUse'].forEach(id => $(id).addEventListener('input', render));
  $('baselineKind').addEventListener('change', render);
  $('language').addEventListener('change', () => { renderReferences(); renderRegions(); render(); advice.refresh(); });
  productChoice.restore(); renderReferences(); render();
})();
