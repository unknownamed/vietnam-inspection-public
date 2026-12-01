/* Manual operator console; offline references and revision-bound reports. */
const $ = (id) => document.getElementById(id);
const dictionaries = {
  ko: {
    skip:"본문으로 이동", brandSub:"부품 검사 시스템", mainNav:"주 메뉴", inspection:"검사 작업", workspace:"검토 작업공간", language:"표시 언어", workOrder:"작업 목록", inspectionQueue:"검사 대기열", newInspection:"사진 등록", searchPlaceholder:"품번 · 파일명 검색", recentInspections:"최근 등록", refresh:"새로고침", originalPreserved:"검사 이미지 보존", inspectionImage:"검사 이미지", inspectionWorkspace:"검사 작업", selectImage:"검사할 사진을 등록하세요", drawHint:"이미지 위를 드래그해 의심 영역을 지정합니다", addRegion:"영역 지정", zoom:"확대", fit:"화면 맞춤", emptyTitle:"사진 한 장에서 검토를 시작합니다", emptyDescription:"부품 사진을 등록하고 검사 영역을 확인하세요.", selectFile:"사진 선택", imageAwaiting:"이미지 등록 대기", analysisPaused:"자동 분석을 사용할 수 없습니다", manualAvailable:"사진 등록과 작업자 검토를 사용할 수 있습니다.", analyze:"사진 분석", analysisFlow:"분석 흐름", reviewHistory:"검토 이력", openReport:"검사 보고서", reviewPanel:"검사 검토", suspectedRegions:"의심 영역", regionReview:"영역 검토", deleteRegion:"영역 삭제", regionCrop:"선택한 영역 확대", defectType:"결함 유형", confidence:"신뢰도", observation:"관찰 내용", observationPlaceholder:"사진에서 확인한 특징을 기록하세요.", judgmentEvidence:"판정 근거", causeCandidates:"원인 후보", recommendedActions:"조치 권고", operatorReview:"작업자 판정", decision:"검토 판정", decision_pending:"검토 중", decision_ok:"양품", decision_ng:"부적합", decision_hold:"보류", reviewer:"검토자", reviewerPlaceholder:"검토자 이름", reviewNote:"검토 의견", reviewNotePlaceholder:"필요한 검토 의견을 기록하세요.", saveReview:"검토 저장", qualityInspection:"품질 검사", ready:"검토 준비", registerInspection:"검사 작업 등록", close:"닫기", selectInspectionImage:"검사 사진 선택", dropImage:"파일을 끌어놓거나 선택하세요.", partNumber:"품번", productFamily:"제품군", process:"공정", operator:"등록자", cancel:"취소", register:"등록", noInspections:"등록된 검사 작업이 없습니다.", noSearchResults:"검색 결과가 없습니다.", noRegionsSelected:"검사 사진을 먼저 선택하세요.", noRegions:"확인할 영역을 이미지에 지정하세요.", registered:"등록 완료", analyzed:"분석 완료", reviewed:"검토 완료", origin_operator:"작업자 지정", origin_model:"모델 검출", unsaved:"저장 전 변경", saved:"저장 완료", registeredToast:"검사 사진을 등록했습니다.", savedToast:"검토 내용을 저장했습니다.", regionDeleted:"의심 영역을 삭제했습니다.", regionAdded:"의심 영역을 추가했습니다.", regionLabel:"영역 {number}", regionCount:"의심 영역 {count}개", source:"참고 자료", discardChanges:"저장하지 않은 변경사항이 있습니다. 변경을 취소하고 이동하시겠습니까?", deleteConfirm:"선택한 의심 영역을 삭제하시겠습니까?", reportUnsaved:"저장 전 변경은 보고서에 포함되지 않습니다. 저장된 보고서를 여시겠습니까?", requireReviewer:"검토자 이름을 입력하세요.", ngNeedsRegion:"부적합 판정에는 의심 영역을 지정하세요.", okNeedsNoRegions:"양품 판정 전 의심 영역을 검토하고 삭제하세요.", conflict:"다른 검토에서 내용이 변경되었습니다. 최신 내용을 불러오시겠습니까? 저장하지 않은 변경은 취소됩니다.", conflictKept:"변경 내용을 유지했습니다. 최신 기록을 확인한 후 다시 검토하세요.", requestError:"요청을 완료하지 못했습니다. 잠시 후 다시 확인하세요.", networkError:"작업공간에 연결할 수 없습니다. 연결 상태를 확인하세요.", inputError:"입력 항목과 검토 내용을 확인하세요.", imageError:"PNG 또는 JPG 사진을 선택하세요.", imageSizeError:"사진은 40MB 이하로 등록하세요.", forbiddenError:"요청을 처리할 수 없습니다. 작업공간 주소를 확인하세요.", notFoundError:"검사 기록을 찾을 수 없습니다. 목록을 새로고침하세요.", analysisError:"사진 분석을 완료하지 못했습니다. 다시 확인하세요.", pausedError:"자동 분석을 사용할 수 없습니다.", busy:"처리 중", imageLoadError:"검사 이미지를 불러오지 못했습니다.", loading:"불러오는 중", analyzing:"분석 중", analysisReady:"자동 분석 가능", analysisReadyDescription:"분석 결과를 확인한 후 작업자 판정을 저장하세요.", noHistory:"등록된 검토 이력이 없습니다.", history_registered:"사진 등록", history_reviewed:"검토 저장", history_analyzed:"사진 분석", history_review:"검토 저장", history_analysis:"사진 분석", history_created:"사진 등록", revision:"검토 버전", inputImage:"입력 이미지", analysisResult:"영역 검토 결과", referenceEvidence:"참조 근거", operatorConfirmation:"작업자 검토", manualAnalysis:"작업자가 지정한 영역 {count}개", modelAnalysis:"모델 검출 영역 {count}개", referenceCount:"참조 자료 {count}건", reviewNotSaved:"검토 대기", savedVersion:"저장 버전 {revision}", coordinateRegion:"좌표로 영역 지정", coordinateHelp:"이미지 왼쪽 위를 기준으로 위치와 크기를 입력하세요.", xPosition:"가로 위치 (%)", yPosition:"세로 위치 (%)", regionWidth:"너비 (%)", regionHeight:"높이 (%)", invalidCoordinates:"영역의 위치와 크기가 이미지 범위를 벗어났습니다.", unspecified:"미지정", unclassified:"미분류", defect_scratch:"스크래치", defect_dent:"찍힘", defect_burr:"버", defect_contamination:"이물·오염", defect_crack:"균열", defect_missing:"누락", defect_deformation:"변형", defect_other:"기타", family_bracket:"브래킷", family_housing:"하우징", family_cover:"커버", family_frame:"프레임", family_other:"기타", details:"상세 보기"
  },
  vi: {
    skip:"Chuyển đến nội dung", brandSub:"Hệ thống kiểm tra linh kiện", mainNav:"Điều hướng chính", inspection:"Kiểm tra", workspace:"Không gian kiểm duyệt", language:"Ngôn ngữ hiển thị", workOrder:"Danh sách công việc", inspectionQueue:"Hàng đợi kiểm tra", newInspection:"Đăng ký ảnh", searchPlaceholder:"Tìm mã chi tiết · tên tệp", recentInspections:"Đăng ký gần đây", refresh:"Làm mới", originalPreserved:"Lưu giữ ảnh kiểm tra", inspectionImage:"Ảnh kiểm tra", inspectionWorkspace:"Công việc kiểm tra", selectImage:"Đăng ký ảnh để kiểm tra", drawHint:"Kéo trên ảnh để xác định vùng nghi ngờ", addRegion:"Chọn vùng", zoom:"Phóng to", fit:"Vừa màn hình", emptyTitle:"Bắt đầu kiểm tra từ một ảnh", emptyDescription:"Đăng ký ảnh linh kiện và kiểm tra vùng nghi ngờ.", selectFile:"Chọn ảnh", imageAwaiting:"Chờ đăng ký ảnh", analysisPaused:"Chưa hỗ trợ phân tích tự động", manualAvailable:"Có thể đăng ký ảnh và kiểm tra thủ công.", analyze:"Phân tích ảnh", analysisFlow:"Luồng phân tích", reviewHistory:"Lịch sử kiểm duyệt", openReport:"Báo cáo kiểm tra", reviewPanel:"Kiểm duyệt kết quả", suspectedRegions:"Vùng nghi ngờ", regionReview:"Kiểm tra vùng", deleteRegion:"Xóa vùng", regionCrop:"Ảnh phóng to vùng đã chọn", defectType:"Loại khuyết tật", confidence:"Độ tin cậy", observation:"Đặc điểm quan sát", observationPlaceholder:"Ghi đặc điểm quan sát được trên ảnh.", judgmentEvidence:"Căn cứ đánh giá", causeCandidates:"Nguyên nhân có thể", recommendedActions:"Khuyến nghị xử lý", operatorReview:"Đánh giá của người kiểm tra", decision:"Kết luận kiểm tra", decision_pending:"Đang xét", decision_ok:"Đạt", decision_ng:"Không đạt", decision_hold:"Tạm giữ", reviewer:"Người kiểm tra", reviewerPlaceholder:"Họ tên người kiểm tra", reviewNote:"Ý kiến kiểm tra", reviewNotePlaceholder:"Ghi ý kiến kiểm tra nếu cần.", saveReview:"Lưu kiểm duyệt", qualityInspection:"Kiểm tra chất lượng", ready:"Sẵn sàng kiểm duyệt", registerInspection:"Đăng ký công việc kiểm tra", close:"Đóng", selectInspectionImage:"Chọn ảnh kiểm tra", dropImage:"Kéo thả hoặc chọn tệp ảnh.", partNumber:"Mã chi tiết", productFamily:"Nhóm sản phẩm", process:"Công đoạn", operator:"Người đăng ký", cancel:"Hủy", register:"Đăng ký", noInspections:"Chưa có công việc kiểm tra.", noSearchResults:"Không có kết quả tìm kiếm.", noRegionsSelected:"Chọn ảnh kiểm tra trước.", noRegions:"Xác định vùng cần kiểm tra trên ảnh.", registered:"Đã đăng ký", analyzed:"Đã phân tích", reviewed:"Đã kiểm duyệt", origin_operator:"Người kiểm tra chọn", origin_model:"Mô hình phát hiện", unsaved:"Chưa lưu thay đổi", saved:"Đã lưu", registeredToast:"Đã đăng ký ảnh kiểm tra.", savedToast:"Đã lưu nội dung kiểm duyệt.", regionDeleted:"Đã xóa vùng nghi ngờ.", regionAdded:"Đã thêm vùng nghi ngờ.", regionLabel:"Vùng {number}", regionCount:"{count} vùng nghi ngờ", source:"Tài liệu tham khảo", discardChanges:"Có thay đổi chưa lưu. Hủy thay đổi và chuyển công việc?", deleteConfirm:"Xóa vùng nghi ngờ đã chọn?", reportUnsaved:"Báo cáo không bao gồm thay đổi chưa lưu. Mở báo cáo đã lưu?", requireReviewer:"Nhập họ tên người kiểm tra.", ngNeedsRegion:"Cần xác định vùng nghi ngờ trước khi kết luận không đạt.", okNeedsNoRegions:"Kiểm tra và xóa vùng nghi ngờ trước khi kết luận đạt.", conflict:"Nội dung đã được người khác cập nhật. Tải bản mới nhất? Thay đổi chưa lưu sẽ bị hủy.", conflictKept:"Đã giữ thay đổi. Kiểm tra bản mới nhất trước khi kiểm duyệt lại.", requestError:"Không thể hoàn tất yêu cầu. Vui lòng thử lại.", networkError:"Không thể kết nối không gian làm việc. Kiểm tra kết nối.", inputError:"Kiểm tra các trường nhập và nội dung kiểm duyệt.", imageError:"Chọn ảnh PNG hoặc JPG.", imageSizeError:"Đăng ký ảnh không quá 40MB.", forbiddenError:"Không thể xử lý yêu cầu. Kiểm tra địa chỉ không gian làm việc.", notFoundError:"Không tìm thấy bản ghi. Làm mới danh sách kiểm tra.", analysisError:"Không thể hoàn tất phân tích ảnh. Vui lòng kiểm tra lại.", pausedError:"Chưa hỗ trợ phân tích tự động.", busy:"Đang xử lý", imageLoadError:"Không thể tải ảnh kiểm tra.", loading:"Đang tải", analyzing:"Đang phân tích", analysisReady:"Sẵn sàng phân tích tự động", analysisReadyDescription:"Kiểm tra kết quả phân tích trước khi lưu đánh giá.", noHistory:"Chưa có lịch sử kiểm duyệt.", history_registered:"Đăng ký ảnh", history_reviewed:"Lưu kiểm duyệt", history_analyzed:"Phân tích ảnh", history_review:"Lưu kiểm duyệt", history_analysis:"Phân tích ảnh", history_created:"Đăng ký ảnh", revision:"Phiên bản kiểm duyệt", inputImage:"Ảnh đầu vào", analysisResult:"Kết quả kiểm tra vùng", referenceEvidence:"Căn cứ tham khảo", operatorConfirmation:"Kiểm duyệt của người kiểm tra", manualAnalysis:"{count} vùng do người kiểm tra chọn", modelAnalysis:"{count} vùng do mô hình phát hiện", referenceCount:"{count} tài liệu tham khảo", reviewNotSaved:"Chờ kiểm duyệt", savedVersion:"Phiên bản đã lưu {revision}", coordinateRegion:"Chọn vùng bằng tọa độ", coordinateHelp:"Nhập vị trí và kích thước tính từ góc trên bên trái ảnh.", xPosition:"Vị trí ngang (%)", yPosition:"Vị trí dọc (%)", regionWidth:"Chiều rộng (%)", regionHeight:"Chiều cao (%)", invalidCoordinates:"Vị trí hoặc kích thước vùng vượt ngoài ảnh.", unspecified:"Chưa xác định", unclassified:"Chưa phân loại", defect_scratch:"Vết xước", defect_dent:"Vết lõm", defect_burr:"Ba via", defect_contamination:"Dị vật · Bẩn bề mặt", defect_crack:"Vết nứt", defect_missing:"Thiếu chi tiết", defect_deformation:"Biến dạng", defect_other:"Khác", family_bracket:"Giá đỡ", family_housing:"Vỏ chi tiết", family_cover:"Nắp", family_frame:"Khung", family_other:"Khác", details:"Xem chi tiết"
  }
};

Object.assign(dictionaries.ko, {imageDimensionsError:"사진 해상도를 확인하십시오.",material:"소재 분류",evidenceDetails:"상세 근거"});
Object.assign(dictionaries.vi, {imageDimensionsError:"Kiểm tra độ phân giải ảnh.",material:"Phân loại vật liệu",evidenceDetails:"Chi tiết căn cứ"});
Object.assign(dictionaries.ko, {analysisOutsideScope:"선택한 제품군은 자동 분석 검증 범위에 포함되지 않습니다."});
Object.assign(dictionaries.vi, {analysisOutsideScope:"Nhóm sản phẩm đã chọn nằm ngoài phạm vi kiểm chứng phân tích tự động."});
function remember(key, value) { try { localStorage.setItem(`mnc.${key}`, value); } catch { /* Storage is optional. */ } }
function recalled(key) { try { return localStorage.getItem(`mnc.${key}`); } catch { return null; } }
const state = {language:recalled("language") === "vi" ? "vi" : "ko", config:null, items:[], current:null, draft:[], selected:null, dirty:false, busy:false, draw:false, dragging:null, zoom:1, file:null, toastTimer:null, selectionRequest:0};
const t = (key, params = {}) => Object.entries(params).reduce((result, [name,value]) => result.replaceAll(`{${name}}`, String(value)), dictionaries[state.language][key] || dictionaries.ko[key] || key);
const clone = (value) => structuredClone(value);
const clean = (value) => typeof value === "string" ? value.trim() : "";
const countFormat = (value) => new Intl.NumberFormat(state.language === "ko" ? "ko-KR" : "vi-VN").format(value);
const dateFormat = (value) => { const date = new Date(value); return Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat(state.language === "ko" ? "ko-KR" : "vi-VN", {month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit"}).format(date) : ""; };
function element(tag, className, text) { const result = document.createElement(tag); if(className) result.className = className; if(text !== undefined) result.textContent = String(text); return result; }
function icon(id) { const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.classList.add("icon"); svg.setAttribute("aria-hidden", "true"); const use = document.createElementNS(svg.namespaceURI,"use"); use.setAttribute("href", `#i-${id}`); svg.append(use); return svg; }
function safeURL(value) { try { const url = new URL(value); return ["http:","https:"].includes(url.protocol) && !url.username && !url.password ? url.href : null; } catch { return null; } }
function imageURL(item) { return `/api/inspections/${encodeURIComponent(item.id)}/image`; }
function labelFrom(items, id, prefix) { const match = items?.find((item) => item.id === id); return match?.labels?.[state.language] || (id === "unspecified" ? t("unspecified") : t(`${prefix}_${id || "other"}`)); }
function defectLabel(id) { return labelFrom(state.config?.defect_types, id, "defect"); }
function familyLabel(id) { return labelFrom(state.config?.product_families, id, "family"); }
function currentFinding() { return state.draft.find((finding) => finding.id === state.selected); }
function trustedUnchanged(finding) { const original = state.current?.findings.find((entry) => entry.id === finding.id); return !!original && original.defect_type === finding.defect_type && ["x","y","width","height"].every((key) => original.box[key] === finding.box[key]); }
function visibleEvidence(finding) { return trustedUnchanged(finding) ? (finding.evidence || []).filter((entry) => clean(entry.title)) : []; }
function confidenceOf(finding) { const confidence = finding?.confidence; return trustedUnchanged(finding) && confidence && Number.isFinite(confidence.value) && confidence.value > 0 && confidence.value <= 1 && clean(confidence.calibration_id) && confidence.product_families?.includes(state.current.product_family) ? confidence.value : null; }
function percent(value) { return new Intl.NumberFormat(state.language === "ko" ? "ko-KR" : "vi-VN", {style:"percent",maximumFractionDigits:1}).format(value); }

async function request(url, options = {}) {
  let response;
  try { response = await fetch(url, {credentials:"same-origin",...options}); }
  catch { const error = new Error("networkError"); error.status = 0; throw error; }
  if(!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const code = payload?.detail?.code;
    const key = ({execution_paused:"pausedError",model_not_selected:"pausedError",image_size:"imageSizeError",image_dimensions:"imageDimensionsError",image_format:"imageError",invalid_image:"imageError",origin_denied:"forbiddenError",not_found:"notFoundError",revision_conflict:"conflict",invalid_review:"inputError",invalid_input:"inputError",product_family:"inputError",material:"inputError"})[code]
      || ({403:"forbiddenError",404:"notFoundError",409:"conflict",413:"imageSizeError",415:"imageError",422:"inputError",423:"pausedError",502:"analysisError"})[response.status] || "requestError";
    const error = new Error(key); error.status = response.status; throw error;
  }
  try { return await response.json(); } catch { throw new Error("requestError"); }
}
function toast(key, isError = false) { clearTimeout(state.toastTimer); $("toast").textContent = t(key); $("toast").classList.toggle("error",isError); $("toast").hidden = false; state.toastTimer = setTimeout(() => { $("toast").hidden = true; },isError ? 7000 : 4000); }
function reportError(error) { toast(dictionaries.ko[error?.message] ? error.message : "requestError",true); }
function setBusy(value) { state.busy = value; $("footerStatus").textContent = t(value ? "busy" : "ready"); updateControls(); }
function markDirty() { state.dirty = true; $("saveStatus").textContent = t("unsaved"); }
function canDiscard() { return !state.dirty || window.confirm(t("discardChanges")); }
function setDraw(value) { state.draw = value && !!state.current; $("drawRegion").setAttribute("aria-pressed",String(state.draw)); $("imageFrame").classList.toggle("drawing",state.draw); $("drawMessage").hidden = !state.draw; $("regionCount").hidden = state.draw; if(!state.draw) { state.dragging = null; $("regionOverlay").querySelector(".draft-region")?.remove(); } }
function updateControls() {
  const unavailable = !state.current || state.busy;
  ["drawRegion","manualRegion","zoomIn","fitImage","saveReview","openFlow","openHistory","openReport"].forEach((id) => { $(id).disabled = unavailable; });
  $("reviewFields").disabled = unavailable;
  ["defectType","observation","deleteRegion"].forEach((id) => { $(id).disabled = unavailable; });
  $("newInspection").disabled = state.busy; $("emptyUpload").disabled = state.busy; $("uploadSubmit").disabled = state.busy;
  const releaseScope = state.config?.operational_release?.supported_product_families;
  $("analyze").disabled = unavailable || !state.config?.execution?.inference || (releaseScope && !releaseScope.includes(state.current?.product_family));
}
function applyLanguage() {
  document.documentElement.lang = state.language;
  document.title = `M&C · ${t("inspection")}`;
  $("language").value = state.language;
  for(const node of document.querySelectorAll("[data-i18n]")) node.textContent = t(node.dataset.i18n);
  for(const [data,attribute] of [["i18nPlaceholder","placeholder"],["i18nTitle","title"],["i18nAria","aria-label"]]) for(const node of document.querySelectorAll(`[data-${data.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)}]`)) node.setAttribute(attribute,t(node.dataset[data]));
  document.querySelector(".brand").setAttribute("aria-label",`M&C · ${t("inspection")}`);
  renderOptions(); renderList(); renderCurrent(false);
  $("selectedFilename").textContent = state.file?.name || t("selectInspectionImage");
  $("footerStatus").textContent = t(state.busy ? "busy" : "ready");
  $("toast").hidden = true;
  if($("detailDialog").open) $("detailDialog").close();
}
function renderOptions() {
  const familyValue = $("productFamily").value || "unspecified";
  const families = state.config?.product_families?.length ? state.config.product_families : [{id:"unspecified",labels:{ko:dictionaries.ko.unspecified,vi:dictionaries.vi.unspecified}}];
  $("productFamily").replaceChildren(...families.map((item) => { const option = element("option","",item.labels[state.language]); option.value = item.id; return option; }));
  $("productFamily").value = families.some((item) => item.id === familyValue) ? familyValue : "unspecified";
  for(const [id,items] of [["material",state.config?.materials],["process",state.config?.processes]]) {
    const selected = $(id).value || "unspecified";
    const entries = items?.length ? items : [{id:"unspecified",labels:{ko:dictionaries.ko.unspecified,vi:dictionaries.vi.unspecified}}];
    $(id).replaceChildren(...entries.map((item) => { const option = element("option","",item.labels[state.language]); option.value = item.id; return option; }));
    $(id).value = entries.some((item) => item.id === selected) ? selected : "unspecified";
  }
  const defects = state.config?.defect_types?.length ? state.config.defect_types : ["scratch","dent","burr","contamination","crack","missing","deformation","other"].map((id) => ({id}));
  const defectValue = currentFinding()?.defect_type || "other";
  $("defectType").replaceChildren(...defects.map((item) => { const option = element("option","",defectLabel(item.id)); option.value = item.id; return option; }));
  $("defectType").value = defectValue;
}
function inspectionName(item) { return clean(item.part_number) || item.filename; }
function decisionName(item) { return item.review_decision !== "pending" ? t(`decision_${item.review_decision}`) : t(item.status || "registered"); }
function renderList() {
  $("workCount").textContent = countFormat(state.items.length);
  const query = $("search").value.trim().toLocaleLowerCase();
  const items = state.items.filter((item) => `${item.part_number} ${item.filename}`.toLocaleLowerCase().includes(query));
  const rows = items.map((item) => {
    const row = element("button", `work-row${item.id === state.current?.id ? " selected" : ""}`);
    row.type = "button"; row.setAttribute("aria-pressed",String(item.id === state.current?.id)); row.setAttribute("aria-label",`${inspectionName(item)} · ${decisionName(item)}`);
    const top = element("span","work-row-top"); top.append(element("span","work-row-name",inspectionName(item)),element("span",`work-row-dot ${item.review_decision || ""}`));
    row.append(top,element("span","work-row-file",clean(item.part_number) ? item.filename : familyLabel(item.product_family)),element("span","work-row-time",dateFormat(item.updated_at || item.created_at)));
    row.addEventListener("click",() => selectInspection(item.id)); return row;
  });
  if(!rows.length) rows.push(element("p","empty-worklist",t(query ? "noSearchResults" : "noInspections")));
  $("workList").replaceChildren(...rows);
}
function renderMetadata() {
  const item = state.current;
  const catalogText = (items,value) => value && value !== "unspecified" ? (items?.find((entry) => entry.id === value)?.labels?.[state.language] || clean(value)) : "";
  const values = [["productFamily",familyLabel(item.product_family)],["material",catalogText(state.config?.materials,item.material)],["process",catalogText(state.config?.processes,item.process)],["operator",clean(item.operator)]];
  const nodes = values.filter(([,value]) => value).map(([label,value]) => { const block = element("div"); block.append(element("dt","",t(label)),element("dd","",value)); return block; });
  $("inspectionMeta").replaceChildren(...nodes); $("inspectionMeta").hidden = !nodes.length;
}
function renderCurrent(resetInputs = true) {
  const item = state.current;
  $("emptyViewer").hidden = !!item; $("imageFrame").hidden = !item;
  $("inspectionStatus").hidden = !item;
  $("findingDetail").hidden = !currentFinding();
  $("saveStatus").textContent = state.dirty ? t("unsaved") : "";
  const release = state.config?.operational_release;
  const outsideScope = !!(item && release && !release.supported_product_families.includes(item.product_family));
  const analysisReady = !!state.config?.execution?.inference && !outsideScope;
  const analysisTitle = $("analysisState").querySelector("strong");
  const analysisText = $("analysisDescription");
  analysisTitle.textContent = t(analysisReady ? "analysisReady" : "analysisPaused");
  analysisText.textContent = t(analysisReady ? "analysisReadyDescription" : "manualAvailable");
  if(outsideScope) analysisText.textContent = t("analysisOutsideScope");
  else if(release?.scope_note?.[state.language]) analysisText.textContent = release.scope_note[state.language];
  if(!item) {
    $("inspectionTitle").textContent = t("selectImage"); $("inspectionMeta").hidden = true;
    $("viewerInfo").textContent = t("imageAwaiting"); $("regionCount").textContent = "";
    renderFindings(); updateControls(); return;
  }
  $("inspectionTitle").textContent = inspectionName(item);
  $("inspectionStatus").textContent = decisionName(item);
  $("inspectionStatus").className = `status-tag ${item.review_decision || ""}`;
  renderMetadata();
  const image = $("inspectionImage");
  const url = imageURL(item);
  if(image.getAttribute("src") !== url) image.setAttribute("src",url);
  image.alt = `${t("inspectionImage")} · ${item.filename}`;
  $("viewerInfo").textContent = `${item.image_width} × ${item.image_height} px`;
  if(resetInputs) {
    $("reviewer").value = item.reviewer || recalled("reviewer") || "";
    $("reviewNote").value = item.review_note || "";
    setDecision(item.review_decision || "pending",false);
  }
  renderFindings(); renderFindingDetail(); resizeImage(); updateControls();
}
function renderFindings() {
  $("findingCount").textContent = countFormat(state.draft.length);
  $("regionCount").textContent = state.current ? t("regionCount",{count:countFormat(state.draft.length)}) : "";
  const rows = state.draft.map((finding,index) => {
    const row = element("button",`finding-row${finding.id === state.selected ? " selected" : ""}`); row.type = "button";
    row.setAttribute("aria-pressed",String(finding.id === state.selected)); row.setAttribute("aria-label",`${t("regionLabel",{number:index+1})} · ${defectLabel(finding.defect_type)}`);
    const info = element("span","finding-row-info"); info.append(element("strong","",defectLabel(finding.defect_type)),element("span","finding-origin",t(`origin_${trustedUnchanged(finding) ? finding.origin : "operator"}`)));
    row.append(element("span","finding-number",String(index+1).padStart(2,"0")),info);
    const confidence = confidenceOf(finding); if(confidence !== null) row.append(element("span","finding-row-confidence",percent(confidence)));
    row.append(icon("chevron")); row.addEventListener("click",() => selectFinding(finding.id)); return row;
  });
  if(!rows.length) rows.push(element("p","empty-finding",t(state.current ? "noRegions" : "noRegionsSelected")));
  $("findingList").replaceChildren(...rows); renderRegions();
}
function selectFinding(id) { state.selected = id; renderFindings(); renderFindingDetail(); }
function renderFindingDetail() {
  const finding = currentFinding(); $("findingDetail").hidden = !finding;
  if(!finding) return;
  $("defectType").value = finding.defect_type;
  $("observation").value = finding.observation || "";
  const confidence = confidenceOf(finding); $("confidenceRow").hidden = confidence === null; $("confidenceValue").textContent = confidence === null ? "" : percent(confidence);
  const evidence = visibleEvidence(finding);
  $("evidenceSection").hidden = !evidence.length;
  $("evidenceList").replaceChildren(...evidence.map((entry) => evidenceCard(entry)));
  renderClaims("causesSection","causeList",finding.cause_candidates,evidence);
  renderClaims("actionsSection","actionList",finding.recommended_actions,evidence);
  renderCrop(finding);
}
function evidenceCard(entry, expanded = false) {
  const title = entry.title_translations?.[state.language] || entry.title;
  const card = element("article","evidence-card"); card.append(element("h4","",title));
  const excerpt = entry.excerpt_translations?.[state.language] || entry.excerpt;
  if(clean(excerpt)) card.append(element("p",expanded ? "" : "evidence-excerpt",excerpt));
  if(!expanded) {
    const details = element("button","text-button evidence-details",t("evidenceDetails")); details.type = "button";
    details.addEventListener("click",() => showDetail(title,[evidenceCard(entry,true)]));
    card.append(details);
  }
  const url = safeURL(entry.source_url); if(url) { const link = element("a","evidence-link",t("source")); link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer"; link.append(icon("external")); card.append(link); }
  return card;
}
function renderClaims(sectionId,listId,claims,evidence) {
  const accepted = (claims || []).filter((claim) => clean(claim.text) && claim.evidence_ids?.length && claim.evidence_ids.every((id) => evidence.some((entry) => entry.id === id)));
  $(sectionId).hidden = !accepted.length;
  $(listId).replaceChildren(...accepted.map((claim) => {
    const block = element("div","text-evidence"); block.append(element("p","",claim.text_translations?.[state.language] || claim.text));
    const refs = element("div","evidence-reference");
    for(const id of claim.evidence_ids) { const entry = evidence.find((candidate) => candidate.id === id); const title = entry.title_translations?.[state.language] || entry.title; const button = element("button","",title); button.type = "button"; button.addEventListener("click",() => showDetail(title,[evidenceCard(entry,true)])); refs.append(button); }
    block.append(refs); return block;
  }));
}
function renderCrop(finding) {
  const crop = $("cropPreview"); const {box} = finding; const width = crop.clientWidth || 260; const height = crop.clientHeight || 124;
  const naturalWidth = state.current.image_width; const naturalHeight = state.current.image_height;
  const padding = .2;
  const scale = Math.min(width/(box.width*naturalWidth*(1+padding)),height/(box.height*naturalHeight*(1+padding)));
  const backgroundWidth = naturalWidth*scale; const backgroundHeight = naturalHeight*scale;
  crop.style.backgroundImage = `url("${imageURL(state.current)}")`;
  crop.style.backgroundSize = `${backgroundWidth}px ${backgroundHeight}px`;
  crop.style.backgroundPosition = `${width/2-(box.x+box.width/2)*backgroundWidth}px ${height/2-(box.y+box.height/2)*backgroundHeight}px`;
}
function svgNode(tag,attributes) { const node = document.createElementNS("http://www.w3.org/2000/svg",tag); for(const [key,value] of Object.entries(attributes)) node.setAttribute(key,String(value)); return node; }
function renderRegions() {
  const overlay = $("regionOverlay"); overlay.replaceChildren();
  if(!state.current) return;
  const width = state.current.image_width, height = state.current.image_height;
  overlay.setAttribute("viewBox",`0 0 ${width} ${height}`);
  const scale = ($("imageFrame").getBoundingClientRect().width || 500)/width;
  const labelSize = 22/scale;
  state.draft.forEach((finding,index) => {
    const {box} = finding; const x = box.x*width, y = box.y*height;
    const group = svgNode("g",{class:`region-group${finding.id === state.selected ? " selected" : ""}`,role:"button",tabindex:"0","aria-label":`${t("regionLabel",{number:index+1})} · ${defectLabel(finding.defect_type)}`,"aria-pressed":String(finding.id === state.selected)});
    group.append(svgNode("rect",{class:"region-box",x,y,width:box.width*width,height:box.height*height}));
    const labelX = Math.min(x,width-labelSize), labelY = Math.max(0,y-labelSize);
    group.append(svgNode("rect",{class:"region-label-background",x:labelX,y:labelY,width:labelSize,height:labelSize,rx:2/scale}));
    const number = svgNode("text",{class:"region-number",x:labelX+labelSize/2,y:labelY+labelSize*.68,"font-size":11/scale,"text-anchor":"middle"}); number.textContent = String(index+1); group.append(number);
    group.addEventListener("click",() => { if(!state.draw) selectFinding(finding.id); });
    group.addEventListener("keydown",(event) => { if(["Enter"," "].includes(event.key)) {event.preventDefault();selectFinding(finding.id);} });
    overlay.append(group);
  });
}
function resizeImage() {
  if(!state.current) return;
  const viewport = $("imageViewport");
  const availableWidth = Math.max(120,viewport.clientWidth - (window.innerWidth <= 720 ? 24 : 48));
  const availableHeight = Math.max(160,viewport.clientHeight - 48);
  const fit = Math.min(availableWidth/state.current.image_width,availableHeight/state.current.image_height,1);
  $("imageFrame").style.width = `${Math.max(1,state.current.image_width*fit*state.zoom)}px`;
  renderRegions(); if(currentFinding()) renderCrop(currentFinding());
}
function setDecision(value, dirty = true) { for(const button of document.querySelectorAll("[data-decision]")) { const selected = button.dataset.decision === value; button.classList.toggle("selected",selected); button.setAttribute("aria-pressed",String(selected)); } if(dirty) markDirty(); }
function selectedDecision() { return document.querySelector("[data-decision].selected")?.dataset.decision || "pending"; }
function adoptInspection(item) {
  state.current = item; state.draft = clone(item.findings || []); state.selected = state.draft[0]?.id || null; state.dirty = false; state.zoom = 1; setDraw(false);
  const index = state.items.findIndex((entry) => entry.id === item.id);
  if(index >= 0) state.items[index] = item; else state.items.unshift(item);
  renderList(); renderCurrent(true);
}
async function refreshList() { const data = await request("/api/inspections"); state.items = data.items || []; renderList(); }
async function selectInspection(id) {
  if(state.busy || (state.current?.id === id)) return;
  if(!canDiscard()) return;
  const selectionRequest = ++state.selectionRequest;
  setBusy(true);
  try { const item = await request(`/api/inspections/${encodeURIComponent(id)}`); if(selectionRequest === state.selectionRequest) adoptInspection(item); }
  catch(error) { reportError(error); }
  finally { if(selectionRequest === state.selectionRequest) setBusy(false); }
}
async function handleConflict() {
  if(window.confirm(t("conflict"))) { const latest = await request(`/api/inspections/${encodeURIComponent(state.current.id)}`); adoptInspection(latest); }
  else toast("conflictKept");
}
async function saveReview() {
  if(!state.current || state.busy) return;
  const reviewer = $("reviewer").value.trim();
  if(!reviewer) { toast("requireReviewer",true); $("reviewer").focus(); return; }
  const decision = selectedDecision();
  if(decision === "ng" && !state.draft.length) { toast("ngNeedsRegion",true); $("drawRegion").focus(); return; }
  if(decision === "ok" && state.draft.length) { toast("okNeedsNoRegions",true); return; }
  setBusy(true);
  try {
    const payload = {expected_revision:state.current.revision,reviewer,decision,findings:state.draft,note:clean($("reviewNote").value) || null};
    const result = await request(`/api/inspections/${encodeURIComponent(state.current.id)}/review`,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    remember("reviewer",reviewer); const selected = state.selected; adoptInspection(result); if(state.draft.some((entry) => entry.id === selected)) selectFinding(selected); toast("savedToast");
  } catch(error) { if(error.status === 409) { try { await handleConflict(); } catch(nextError) { reportError(nextError); } } else reportError(error); }
  finally { setBusy(false); }
}
function openUpload() { if(state.busy || !canDiscard()) return; $("uploadForm").reset(); state.file = null; $("selectedFilename").textContent = t("selectInspectionImage"); $("uploadError").hidden = true; renderOptions(); $("uploadDialog").showModal(); }
function chooseFile(file) {
  $("uploadError").hidden = true;
  if(!file || !(file.type ? ["image/png","image/jpeg"].includes(file.type) : /\.(png|jpe?g)$/i.test(file.name))) { $("uploadError").textContent = t("imageError"); $("uploadError").hidden = false; state.file = null; $("selectedFilename").textContent = t("selectInspectionImage"); return false; }
  if(file.size > 40*1024*1024) { $("uploadError").textContent = t("imageSizeError"); $("uploadError").hidden = false; state.file = null; return false; }
  state.file = file; $("selectedFilename").textContent = file.name; return true;
}
async function uploadInspection(event) {
  event.preventDefault(); if(state.busy) return;
  if(!state.file) { $("uploadError").textContent = t("imageError"); $("uploadError").hidden = false; return; }
  const form = new FormData(); form.append("file",state.file,state.file.name);
  for(const [field,id] of [["part_number","partNumber"],["product_family","productFamily"],["material","material"],["process","process"],["operator","operator"]]) form.append(field,$(id).value.trim() || (["product_family","material","process"].includes(field) ? "unspecified" : ""));
  setBusy(true);
  try { const item = await request("/api/inspections",{method:"POST",body:form}); $("uploadDialog").close(); adoptInspection(item); toast("registeredToast"); }
  catch(error) { $("uploadError").textContent = t(dictionaries.ko[error.message] ? error.message : "requestError"); $("uploadError").hidden = false; }
  finally { setBusy(false); }
}
async function analyze() {
  if(!state.current || state.busy || !state.config?.execution?.inference || !canDiscard()) return;
  setBusy(true); $("footerStatus").textContent = t("analyzing");
  try { const result = await request(`/api/inspections/${encodeURIComponent(state.current.id)}/analyze`,{method:"POST"}); adoptInspection(result); }
  catch(error) { reportError(error); }
  finally { setBusy(false); }
}
function addManualRegion(box) {
  if(!state.current || state.busy) return;
  const finding = {id:crypto.randomUUID(),box,defect_type:"other",origin:"operator",observation:null,confidence:null,evidence:[],cause_candidates:[],recommended_actions:[]};
  state.draft.push(finding); state.selected = finding.id; markDirty(); setDraw(false); renderFindings(); renderFindingDetail(); $("defectType").focus(); toast("regionAdded");
}
function normalizedPoint(event) { const rect = $("regionOverlay").getBoundingClientRect(); return {x:Math.max(0,Math.min(1,(event.clientX-rect.left)/rect.width)),y:Math.max(0,Math.min(1,(event.clientY-rect.top)/rect.height))}; }
function dragBox(start,end) { const round = (value) => Math.round(value*1e6)/1e6; const x = round(Math.min(start.x,end.x)), y = round(Math.min(start.y,end.y)); return {x,y,width:Math.min(round(Math.abs(end.x-start.x)),1-x),height:Math.min(round(Math.abs(end.y-start.y)),1-y)}; }
function startDraw(event) { if(!state.draw || state.busy || event.button !== 0) return; event.preventDefault(); state.dragging = {pointer:event.pointerId,start:normalizedPoint(event)}; $("regionOverlay").setPointerCapture(event.pointerId); }
function moveDraw(event) {
  if(!state.dragging || event.pointerId !== state.dragging.pointer) return;
  const box = dragBox(state.dragging.start,normalizedPoint(event));
  let rect = $("regionOverlay").querySelector(".draft-region"); if(!rect) {rect = svgNode("rect",{class:"draft-region","pointer-events":"none"}); $("regionOverlay").append(rect);}
  for(const [key,value] of Object.entries(box)) rect.setAttribute(key,String(value*(["x","width"].includes(key) ? state.current.image_width : state.current.image_height)));
}
function finishDraw(event) {
  if(!state.dragging || event.pointerId !== state.dragging.pointer) return;
  const box = dragBox(state.dragging.start,normalizedPoint(event)); state.dragging = null;
  if($("regionOverlay").hasPointerCapture(event.pointerId)) $("regionOverlay").releasePointerCapture(event.pointerId);
  $("regionOverlay").querySelector(".draft-region")?.remove();
  const dimensions = $("regionOverlay").getBoundingClientRect();
  if(box.width*dimensions.width >= 3 && box.height*dimensions.height >= 3) addManualRegion(box);
}
function openCoordinateRegion() { if(!state.current || state.busy) return; setDraw(false); $("regionForm").reset(); $("regionError").hidden = true; $("regionDialog").showModal(); }
function submitCoordinates(event) {
  event.preventDefault();
  const box = {x:Number($("regionX").value)/100,y:Number($("regionY").value)/100,width:Number($("regionWidth").value)/100,height:Number($("regionHeight").value)/100};
  if(Object.values(box).some((value) => !Number.isFinite(value)) || box.x < 0 || box.y < 0 || box.width <= 0 || box.height <= 0 || box.x+box.width > 1.00000001 || box.y+box.height > 1.00000001) { $("regionError").textContent = t("invalidCoordinates"); $("regionError").hidden = false; return; }
  box.width = Math.min(box.width,1-box.x); box.height = Math.min(box.height,1-box.y);
  $("regionDialog").close(); addManualRegion(box);
}
function showDetail(title,nodes) { $("detailTitle").textContent = title; $("detailBody").replaceChildren(...nodes); if(!$("detailDialog").open) $("detailDialog").showModal(); }
function showFlow() {
  if(!state.current) return;
  const item = state.current; const list = element("ol","flow-list");
  const steps = [{title:"inputImage",text:item.filename,extra:`${item.image_width} × ${item.image_height} px`}];
  const manualCount = state.draft.filter((finding) => !trustedUnchanged(finding) || finding.origin === "operator").length;
  const modelCount = state.draft.length-manualCount;
  const resultText = [manualCount ? t("manualAnalysis",{count:manualCount}) : "",modelCount ? t("modelAnalysis",{count:modelCount}) : ""].filter(Boolean).join(" · ");
  if(resultText) steps.push({title:"analysisResult",text:resultText});
  const evidenceCount = state.draft.reduce((sum,finding) => sum+visibleEvidence(finding).length,0);
  if(evidenceCount) steps.push({title:"referenceEvidence",text:t("referenceCount",{count:evidenceCount})});
  steps.push({title:"operatorConfirmation",text:item.reviewer ? `${item.reviewer} · ${t(`decision_${item.review_decision}`)}` : t("reviewNotSaved"),extra:t("savedVersion",{revision:item.revision})});
  steps.forEach((step,index) => { const row = element("li","flow-step"); const content = element("div"); content.append(element("h3","",t(step.title)),element("p","",step.text)); if(step.extra) content.append(element("p","",step.extra)); row.append(element("span","flow-step-number",String(index+1).padStart(2,"0")),content); list.append(row); });
  showDetail(t("analysisFlow"),[list]);
}
async function showHistory() {
  if(!state.current || state.busy) return;
  const id = state.current.id; setBusy(true);
  try {
    const data = await request(`/api/inspections/${encodeURIComponent(id)}/history`);
    const list = element("ol","history-list");
    for(const entry of [...(data.items || [])].reverse()) {
      const snapshot = entry.snapshot || {}; const row = element("li");
      const eventKey = `history_${entry.event}`;
      row.append(element("strong","",dictionaries[state.language][eventKey] ? t(eventKey) : t("reviewHistory")));
      const summary = [snapshot.reviewer,snapshot.review_decision ? t(`decision_${snapshot.review_decision}`) : null,entry.revision ? `${t("revision")} ${entry.revision}` : null].filter(Boolean).join(" · ");
      if(summary) row.append(element("p","",summary)); if(clean(snapshot.review_note)) row.append(element("p","",snapshot.review_note));
      if(entry.created_at) { const time = element("time","",dateFormat(entry.created_at)); time.dateTime = entry.created_at; row.append(time); }
      list.append(row);
    }
    showDetail(t("reviewHistory"),list.children.length ? [list] : [element("p","empty-inline",t("noHistory"))]);
  } catch(error) { reportError(error); } finally { setBusy(false); }
}
function openReport() { if(!state.current) return; if(state.dirty && !window.confirm(t("reportUnsaved"))) return; window.open(`/api/inspections/${encodeURIComponent(state.current.id)}/report?lang=${state.language}&revision=${state.current.revision}`,"_blank","noopener,noreferrer"); }
function changeTab() { requestAnimationFrame(resizeImage); }

$("language").addEventListener("change",() => {state.language = $("language").value === "vi" ? "vi" : "ko"; remember("language",state.language); applyLanguage();});
$("inspectionTab").addEventListener("click",() => changeTab("inspection"));
document.querySelector(".brand").addEventListener("click",(event) => {event.preventDefault();changeTab("inspection");});
$("search").addEventListener("input",renderList);
$("refreshInspections").addEventListener("click",() => refreshList().catch(reportError));
$("newInspection").addEventListener("click",openUpload); $("emptyUpload").addEventListener("click",openUpload);
$("uploadFile").addEventListener("change",(event) => chooseFile(event.target.files[0])); $("uploadForm").addEventListener("submit",uploadInspection);
for(const eventName of ["dragenter","dragover"]) $("filePicker").addEventListener(eventName,(event) => {event.preventDefault();$("filePicker").classList.add("dragover");});
for(const eventName of ["dragleave","drop"]) $("filePicker").addEventListener(eventName,(event) => {event.preventDefault();$("filePicker").classList.remove("dragover");});
$("filePicker").addEventListener("drop",(event) => { const file = event.dataTransfer?.files?.[0]; if(chooseFile(file)) { const transfer = new DataTransfer(); transfer.items.add(file); $("uploadFile").files = transfer.files; } });
for(const button of document.querySelectorAll("[data-close-dialog]")) button.addEventListener("click",() => {if(!state.busy) $(button.dataset.closeDialog).close();});
$("uploadDialog").addEventListener("cancel",(event) => {if(state.busy) event.preventDefault();});
$("drawRegion").addEventListener("click",(event) => {if(event.detail === 0) openCoordinateRegion();else setDraw(!state.draw);});
$("manualRegion").addEventListener("click",openCoordinateRegion); $("regionForm").addEventListener("submit",submitCoordinates);
$("regionOverlay").addEventListener("pointerdown",startDraw); $("regionOverlay").addEventListener("pointermove",moveDraw); $("regionOverlay").addEventListener("pointerup",finishDraw); $("regionOverlay").addEventListener("pointercancel",() => setDraw(false));
$("zoomIn").addEventListener("click",() => {state.zoom = Math.min(4,state.zoom+1);resizeImage();});
$("fitImage").addEventListener("click",() => {state.zoom = 1;resizeImage();});
$("inspectionImage").addEventListener("load",resizeImage); $("inspectionImage").addEventListener("error",() => toast("imageLoadError",true));
$("defectType").addEventListener("change",() => {const finding = currentFinding();if(!finding || state.busy) return;finding.defect_type = $("defectType").value;markDirty();renderFindings();renderFindingDetail();});
$("observation").addEventListener("input",() => {const finding = currentFinding();if(!finding || state.busy) return;finding.observation = clean($("observation").value) || null;markDirty();});
$("deleteRegion").addEventListener("click",() => {if(state.busy || !currentFinding() || !window.confirm(t("deleteConfirm"))) return;state.draft = state.draft.filter((finding) => finding.id !== state.selected);state.selected = state.draft[0]?.id || null;markDirty();renderFindings();renderFindingDetail();toast("regionDeleted");});
for(const button of document.querySelectorAll("[data-decision]")) button.addEventListener("click",() => setDecision(button.dataset.decision));
$("reviewer").addEventListener("input",markDirty); $("reviewNote").addEventListener("input",markDirty);
$("saveReview").addEventListener("click",saveReview); $("analyze").addEventListener("click",analyze);
$("openFlow").addEventListener("click",showFlow); $("openHistory").addEventListener("click",showHistory); $("openReport").addEventListener("click",openReport);
document.addEventListener("keydown",(event) => {if(event.key === "Escape" && state.draw) {event.preventDefault();setDraw(false);}});
window.addEventListener("beforeunload",(event) => {if(state.dirty) {event.preventDefault();event.returnValue = "";}});
window.addEventListener("resize",resizeImage);
applyLanguage();
const initial = await Promise.allSettled([request("/api/config"),request("/api/inspections")]);
if(initial[0].status === "fulfilled") {state.config = initial[0].value;renderOptions();renderCurrent(false);} else reportError(initial[0].reason);
if(initial[1].status === "fulfilled") {state.items = initial[1].value.items || [];renderList();} else if(initial[0].status === "fulfilled") reportError(initial[1].reason);
