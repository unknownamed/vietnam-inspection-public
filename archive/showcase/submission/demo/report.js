/* View-only enhancement: never issues requests, handles operation clicks, or changes bindings. */
(() => {
  'use strict';
  if (window.__mncReportRedesignV1) return;
  window.__mncReportRedesignV1 = true;
  const byId = id => document.getElementById(id);
  const profile = byId('profileReport');
  const isStandalone = !!profile || document.body.classList.contains('er-editor') || document.body.classList.contains('er-readable');
  if (isStandalone) document.body.classList.add('mnc-report-page');
  const styleFragments = () => {
    byId('reportPanel')?.classList.add('mnc-report-panel');
    for (const id of ['operatorSummaryV1','operatorReportSummaryV1']) byId(id)?.classList.add('mnc-result-summary');
  };
  styleFragments();
  // Existing report code creates summary nodes after its read completes.
  let queued = false;
  const observe = new MutationObserver(() => {
    if (queued) return;
    queued = true;
    queueMicrotask(() => { queued = false; styleFragments(); });
  });
  observe.observe(document.body, {subtree:true, childList:true});
  // Original v7 refreshes this GET-only link on user change events, but its
  // selected history can also arrive through programmatic option rendering.
  // Synchronize only the existing navigation element; never dispatch a change
  // event (which could trigger an original read) or alter selection/state.
  if (!profile) {
    const history = byId('history'), panel = byId('reportPanel');
    const link = byId('teamProfileFollowupLink'), language = byId('lang');
    if (history && panel && link?.tagName === 'A') {
      const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
      const syncFollowup = () => {
        const selected = history.value || '';
        const valid = uuid.test(selected);
        const lang = language?.value === 'vi' ? 'vi' : 'ko';
        link.hidden = !valid || panel.hidden;
        link.setAttribute('href',valid ? '/product-profile-reports/team-followup/' + selected + '?lang=' + lang : '#');
      };
      new MutationObserver(syncFollowup).observe(history,{
        childList:true,subtree:true,attributes:true,attributeFilter:['value','selected']
      });
      new MutationObserver(syncFollowup).observe(panel,{attributes:true,attributeFilter:['hidden']});
      history.addEventListener('change',syncFollowup);
      language?.addEventListener('change',syncFollowup);
      syncFollowup();
    }
  }
  if (!profile) return;
  const caption = document.createElement('div');
  caption.className = 'mnc-report-caption';
  const revision = document.createElement('strong');
  const note = document.createElement('span');
  caption.append(revision, note);
  // Keep every original control and its parent/event wiring intact.
  profile.insertBefore(caption, byId('message') || byId('editor'));
  const refresh = () => {
    const vi = byId('lang')?.value === 'vi';
    const selected = byId('versions')?.value || '';
    const valid = /^[1-9][0-9]{0,6}$/.test(selected) && Number(selected) <= 1000000;
    revision.textContent = valid ? (vi ? 'Phiên bản đã chọn · R' : '선택 차수 · R') + selected : (vi ? 'Nội dung báo cáo' : '검사 보고서');
    note.textContent = vi ? 'Lưu thay đổi rồi xuất PDF của phiên bản đã lưu.' : '수정 내용을 저장한 뒤 해당 저장 차수를 PDF로 내보내세요.';
  };
  byId('lang')?.addEventListener('change',refresh);
  byId('versions')?.addEventListener('input',refresh);
  byId('versions')?.addEventListener('change',refresh);
  // Existing scripts set .value programmatically, then publish their own status.
  if (byId('message')) new MutationObserver(refresh).observe(byId('message'),{childList:true,subtree:true,characterData:true});
  refresh();
})();

/* Display-only locale adapter. English never enters the existing KO/VI API contract. */
(()=>{'use strict';
  const rows=`품질검사|Quality inspection|Kiểm tra chất lượng
언어|Language|Ngôn ngữ
검사 품목 선택|Select inspection product|Chọn sản phẩm kiểm tra
검사할 품목을 선택하고 사진 등록을 계속하세요.|Choose a product, then continue to photo registration.|Chọn sản phẩm cần kiểm tra rồi tiếp tục đăng ký ảnh.
검사 품목|Inspection product|Sản phẩm kiểm tra
품목 변경|Change product|Đổi sản phẩm
선택 품목 계속|Continue with selected product|Tiếp tục với sản phẩm đã chọn
품목 선택|Select product|Chọn sản phẩm
표면 검사 품목|Surface inspection product|Chi tiết kiểm tra bề mặt
나사산 검사 품목|Thread inspection product|Chi tiết kiểm tra ren
알루미늄 중간 프레임|Aluminum middle frame|Khung giữa nhôm
알루미늄 신형 중간 프레임|Aluminum new middle frame|Khung giữa nhôm kiểu mới
알루미늄 프레임|Aluminum frame|Khung nhôm
알루미늄 프레임 · 신규형|Aluminum frame · new model|Khung nhôm · mẫu mới
검사할 품목을 선택하세요.|Select the product to inspect.|Chọn sản phẩm cần kiểm tra.
의심 부위를 지정·확정한 뒤 해당 부위를 검토합니다.|Select and confirm a suspected region before reviewing it.|Chỉ định và xác nhận vùng nghi ngờ trước khi kiểm tra vùng đó.
검사 사진 등록|Register inspection photo|Đăng ký ảnh kiểm tra
품목과 사진을 등록하고 기준 버전과 검사 영역을 확인하세요.|Register the product and photo, then review the reference version and inspection area.|Đăng ký sản phẩm và ảnh, sau đó kiểm tra phiên bản tham chiếu và vùng kiểm tra.
1. 품목 · 사진|1. Product · Photo|1. Sản phẩm · Ảnh
촬영면|Photo view|Hướng chụp
정면|Front|Mặt trước
후면|Back|Mặt sau
좌측|Left|Bên trái
우측|Right|Bên phải
상면|Top|Mặt trên
하면|Bottom|Mặt dưới
공정 (선택)|Process (optional)|Công đoạn (tùy chọn)
등록 작업자 (선택)|Registered by (optional)|Người đăng ký (tùy chọn)
검사할 품목의 원본 PNG 사진을 선택하세요.|Select the original PNG photo of the product.|Chọn ảnh PNG gốc của sản phẩm cần kiểm tra.
사진 파일|Photo file|Tệp ảnh
사진 등록|Register photo|Đăng ký ảnh
등록 사진 · 선택 기준|Registered photo · Selected reference|Ảnh đã đăng ký · Tham chiếu đã chọn
현재 등록 사진|Current registered photo|Ảnh hiện tại đã đăng ký
등록 사진의 상태 확인 · 계속|Check registered photo · Continue|Kiểm tra trạng thái ảnh · Tiếp tục
2. 기존 기준 버전 선택|2. Select existing reference version|2. Chọn phiên bản tham chiếu hiện có
거래처|Customer|Khách hàng
검토 · 확정 작업자|Reviewed and confirmed by|Người kiểm tra · Xác nhận
기존 기준 조회|Find existing references|Tìm tham chiếu hiện có
기준명 · 버전|Reference name · Version|Tên · Phiên bản tham chiếu
이 기준 버전 선택|Select this reference version|Chọn phiên bản này
기준을 선택하면 현재 사진의 영역과 확정이 초기화됩니다. 현재 사진에서 영역을 직접 저장하고 확정하세요.|Selecting a reference resets the current photo's areas and confirmation. Save and explicitly confirm the areas for this photo.|Chọn tham chiếu sẽ xóa vùng và xác nhận của ảnh hiện tại. Hãy chỉ định, lưu và xác nhận vùng trên ảnh hiện tại.
3. 원 검사 · 사진 전체 영역 검토|3. Original inspection · Review full photo|3. Kiểm tra gốc · Xem vùng toàn ảnh
원 검사는 정면 원본 사진 전체를 한 영역으로 사용합니다. 영역 이름과 전체 범위를 저장한 뒤 별도로 확정하세요. 여러 부위의 ROI는 다음 부위별 화면에서 지정합니다.|The original inspection uses one region covering the full front-view photo. Save its name and full extent, then confirm separately. Set multiple regions on the next screen.|Kiểm tra gốc dùng đúng một vùng bao trọn ảnh gốc mặt trước. Lưu tên và phạm vi toàn ảnh rồi xác nhận riêng. Chỉ định ROI của nhiều bộ phận ở màn hình theo vùng tiếp theo.
사진 전체를 검사 영역으로 지정|Use full photo as inspection area|Chỉ định toàn bộ ảnh làm vùng kiểm tra
현재 사진에만 영역 저장|Save regions for this photo only|Lưu vùng cho ảnh hiện tại
현재 사진의 영역 저장|Save regions for current photo|Lưu vùng cho ảnh hiện tại
검사 영역 명시적 확정|Explicitly confirm inspection area|Xác nhận rõ ràng vùng kiểm tra
부위별 ROI · 검사 화면으로 이동|Continue to region editing · Inspection|Mở màn hình ROI theo vùng · Kiểm tra
품목과 원본 PNG 사진을 선택하세요.|Select a product and an original PNG photo.|Chọn sản phẩm và ảnh PNG gốc.
처리 중입니다.|Processing.|Đang xử lý.
사진을 등록했습니다. 거래처와 검토 작업자를 입력한 뒤 기존 기준을 선택하거나 새 기준을 등록하세요.|Photo registered. Enter the customer and reviewer, then select or create a reference.|Đã đăng ký ảnh. Nhập khách hàng và người kiểm tra, rồi chọn hoặc tạo tham chiếu.
사진은 등록되었습니다. 같은 사진을 다시 등록하지 말고 “등록 사진의 상태 확인 · 계속”을 누르세요.|The photo is already registered. Do not upload it again; use Check registered photo · Continue.|Ảnh đã được đăng ký. Không đăng ký lại ảnh này. Chọn “Kiểm tra trạng thái ảnh · Tiếp tục”.
등록 결과를 확인하지 못했습니다. 같은 사진을 다시 전송하지 마세요. 기존 검사 이력에서 등록 여부를 확인하세요.|Registration could not be confirmed. Do not resend the photo. Check existing inspection history.|Chưa xác định được kết quả đăng ký. Không gửi lại cùng ảnh. Hãy kiểm tra lịch sử kiểm tra để xác nhận ảnh đã đăng ký.
요청을 완료하지 못했습니다. 등록 사진의 상태를 확인한 뒤 계속하세요.|Request could not be completed. Check the registered photo before continuing.|Không hoàn tất được yêu cầu. Kiểm tra trạng thái ảnh đã đăng ký rồi tiếp tục.
입력과 사진 조건을 확인하세요. 기존 사진이 등록되어 있으면 상태 확인으로 계속하세요.|Check the inputs and photo requirements. If already registered, continue by checking its status.|Kiểm tra dữ liệu nhập và điều kiện ảnh. Nếu ảnh đã đăng ký, tiếp tục bằng kiểm tra trạng thái.
다른 변경이 감지되었습니다. 등록 사진의 상태를 확인하고 최신 영역을 검토하세요.|Another change was detected. Check the registered photo and review the latest areas.|Phát hiện thay đổi khác. Kiểm tra trạng thái ảnh và xem lại vùng mới nhất.
거래처와 검토 작업자를 입력하세요.|Enter the customer and reviewer.|Nhập khách hàng và người kiểm tra.
이 거래처·품목·정면에 저장된 기준이 없습니다. 거래처를 확인하세요.|No reference is saved for this customer, product and front view. Check the customer.|Không có tham chiếu đã lưu cho khách hàng, sản phẩm và mặt trước này. Hãy kiểm tra khách hàng.
기준 버전 선택|Select reference version|Chọn phiên bản tham chiếu
기존 기준을 조회했습니다. 이름과 버전을 확인하고 선택하세요.|References loaded. Check the name and version before selecting.|Đã tìm tham chiếu hiện có. Kiểm tra tên và phiên bản trước khi chọn.
기준을 선택했습니다. 현재 사진의 검사 영역을 직접 지정하고 저장하세요.|Reference selected. Set and save the current photo's inspection area.|Đã chọn tham chiếu. Chỉ định và lưu vùng kiểm tra trên ảnh hiện tại.
영역을 저장했습니다. 현재 사진의 범위를 검토한 뒤 명시적으로 확정하세요.|Area saved. Review the current photo's extent and explicitly confirm it.|Đã lưu vùng. Kiểm tra phạm vi trên ảnh hiện tại rồi xác nhận rõ ràng.
검사 영역을 확정했습니다. 부위별 ROI · 검사 화면으로 이동할 수 있습니다.|Inspection area confirmed. Continue to the region inspection screen.|Đã xác nhận vùng kiểm tra. Có thể mở màn hình ROI theo vùng · Kiểm tra.
영역 이름|Area name|Tên vùng
너비|Width|Rộng
높이|Height|Cao
영역 삭제|Delete area|Xóa vùng
검사 부위|Inspection regions|Vùng kiểm tra
사진 전체|Full photo|Toàn bộ ảnh
개발용 기준|Development reference|Tham chiếu phát triển
허용 범위|Permitted scope|Phạm vi được phép
사진 출처|Photo source|Nguồn ảnh
영역이 변경되었습니다. 저장 후 다시 확정하세요.|Area changed. Save and confirm again.|Vùng đã thay đổi. Lưu rồi xác nhận lại.
4. 새 기준 · 새 기준 버전 저장|4. Save a new reference or version|4. Lưu tham chiếu hoặc phiên bản mới
새 기준 · 버전 이름|New reference · Version name|Tên tham chiếu · Phiên bản mới
사진 출처 (직접 입력)|Photo source (enter manually)|Nguồn ảnh (nhập trực tiếp)
허용 사용 범위 (직접 입력)|Permitted use (enter manually)|Phạm vi sử dụng (nhập trực tiếp)
기준 분류|Reference category|Phân loại tham chiếu
분류 선택|Select category|Chọn phân loại
그 외 · 현장 승인 의미 없음|Other · Does not imply site approval|Khác · Không có nghĩa đã được phê duyệt tại hiện trường
현재 사진을 새 기준으로 저장|Save current photo as new reference|Lưu ảnh hiện tại làm tham chiếu mới
선택 기준의 새 버전으로 저장|Save new version of selected reference|Lưu phiên bản mới của tham chiếu đã chọn
검사 부위 검토|Review inspection regions|Duyệt các vị trí kiểm tra
전체사진 분석의 위치를 부위별로 표시합니다.|Display full-photo analysis locations by region.|Hiển thị vị trí từ phân tích toàn ảnh theo từng vùng.
영역 그리기|Draw region|Vẽ vùng
선택 삭제|Delete selected|Xóa vùng chọn
영역 묶음 저장|Save region group|Lưu nhóm vùng
묶음 명시 확정|Explicitly confirm group|Xác nhận nhóm vùng
확정 작업자|Confirmed by|Người xác nhận
전체사진 검사 화면|Full-photo inspection|Màn hình kiểm tra toàn ảnh
저장 원 분석 연결|Link saved original analysis|Liên kết phân tích gốc đã lưu
부위 보고서|Region report|Báo cáo theo vùng
의견 새 차수 저장|Save notes as new revision|Lưu phiên bản ý kiến mới
인쇄 / PDF|Print / PDF|In / PDF
선택 부위 이름|Selected region name|Tên vùng chọn
선택 부위 확대|Selected region close-up|Phóng to vùng chọn
원 분석 목록 새로고침|Refresh original analyses|Làm mới danh sách phân tích
과거 차수 · 현재 검사 아님|Past revision · Not current inspection|Phiên bản cũ · không phải kiểm tra hiện tại
현재 차수|Current revision|Phiên bản hiện tại
수정 중 · 저장하고 다시 확정하세요.|Editing · Save and confirm again.|Đang sửa · lưu và xác nhận lại.
저장됨 · 두 부위 이상과 원 기준을 확인해 명시 확정하세요.|Saved · Check at least two regions and the original reference, then explicitly confirm.|Đã lưu · xác nhận ít nhất hai vùng và tham chiếu gốc.
확정됨 · 같은 원사진·기준의 저장 분석을 선택하세요.|Confirmed · Select a saved analysis for the same original photo and reference.|Đã xác nhận · chọn phân tích cùng ảnh/tham chiếu.
부위별 위치 표시를 저장했습니다.|Region location display saved.|Đã lưu hiển thị vị trí theo vùng.
입력·차수·원 기준 확정을 확인하고 새로고침하세요. 자동 재시도하지 않습니다.|Check the inputs, revision and original reference confirmation, then refresh. No automatic retry.|Kiểm tra đầu vào, phiên bản và xác nhận tham chiếu; làm mới. Không tự thử lại.
부위|Region|Vùng
검출 위치 수|Detected locations|Số vị trí hiển thị
표시 영역(픽셀)|Displayed area (pixels)|Vùng hiển thị (pixel)
전체 위치도에 원 분석을 함께 표시합니다.|The overview includes the original analysis.|Hiển thị phân tích gốc trên sơ đồ toàn ảnh.
원 분석 연결|Original analysis link|Liên kết phân tích gốc
작업자 작성 · 자동 분석 아님|Operator notes · Not automatic analysis|Người vận hành viết · không phải mô hình
관찰|Observation|Quan sát
원인 검토|Cause review|Xem xét nguyên nhân
조치|Action|Hành động
담당|Responsible person|Phụ trách
비고|Remarks|Ghi chú
저장 ROI 차수|Saved ROI revision|Phiên bản nhóm ROI
보고서 차수|Report revision|Phiên bản báo cáo
의견을 새 차수로 저장한 뒤 인쇄하세요.|Save the notes as a new revision before printing.|Lưu ý kiến thành phiên bản mới trước khi in.
영역 추가|Add region|Thêm vùng
선택 · 이동|Select · Move|Chọn · Di chuyển
선택 영역 삭제|Delete selected region|Xóa vùng đã chọn
원본 픽셀 · X / Y / 너비 / 높이|Original pixels · X / Y / Width / Height|Pixel ảnh gốc · X / Y / Rộng / Cao
확대|Zoom|Thu phóng
화면 맞춤|Fit to screen|Vừa màn hình
영역 수정 중 · 저장 후 다시 확정하세요.|Editing area · Save and confirm again.|Đang sửa vùng · Lưu và xác nhận lại.
이미지 안의 정수 좌표와 양수 크기를 입력하세요.|Enter integer coordinates inside the image and positive dimensions.|Nhập tọa độ nguyên trong ảnh và kích thước dương.
모델 검사는 원본 전체 영역 1개만 지원합니다. 편집한 부분 영역은 검사할 수 없습니다.|The model supports one full-photo region only. Edited subregions cannot be inspected independently.|Mô hình chỉ hỗ trợ một vùng toàn ảnh gốc. Không thể kiểm tra vùng con đã chỉnh sửa.
확정 부위 검사|Inspect confirmed regions|Kiểm tra vùng đã xác nhận
검사 취소 요청|Request inspection cancellation|Yêu cầu hủy kiểm tra
사진 등록·원 기준 확정 화면|Photo registration · Original reference confirmation|Đăng ký ảnh và xác nhận tham chiếu gốc
수정 중인 부위를 먼저 저장하고 명시 확정하세요.|Save and explicitly confirm the edited regions first.|Lưu và xác nhận rõ ràng các vùng đang chỉnh sửa trước.
처리 중 · 원 모델과 소유 보호가 유지됩니다.|Processing · Original model and ownership safeguards remain active.|Đang xử lý · bảo vệ mô hình và chủ sở hữu vẫn được duy trì.
검사 입장 확인 중|Checking inspection admission|Đang xác nhận quyền thực hiện
취소 중 · 원 요청 종료를 확인합니다.|Cancelling · Checking that the original request has ended.|Đang hủy · chờ xác minh kết thúc yêu cầu gốc.
모델 호출 전 취소 완료|Cancelled before model execution|Đã hủy trước khi gọi mô hình
취소 완료 · 결과를 사용하지 않습니다.|Cancelled · Result will not be used.|Đã hủy · không sử dụng kết quả.
전체사진 원 분석을 부위에 연결했습니다.|Original full-photo analysis linked to regions.|Đã liên kết phân tích toàn ảnh gốc vào các vùng.
검증된 현재 원 분석을 재사용했습니다. 새 추론은 없습니다.|Reused the verified current original analysis. No new inference.|Dùng lại phân tích gốc hiện tại đã xác minh; không suy luận mới.
요청 실패를 보존했습니다. 자동 재검사하지 않습니다.|Failed request preserved. Inspection is not retried automatically.|Đã giữ bằng chứng thất bại; không tự kiểm tra lại.
확인 필요 · 자동 재시도하지 않습니다. 원 결과·비용을 보존합니다.|Verification required · No automatic retry. Original results and costs are preserved.|Cần xác minh; không tự thử lại. Giữ kết quả gốc và chi phí.
다른 사진의 요청이 처리 중입니다.|A request for another photo is processing.|Yêu cầu cho ảnh khác đang được xử lý.
현재 사진의 부위 편집|Edit current photo regions|Sửa các vùng của ảnh hiện tại
현재 사진의 결과 · 보고서|Current photo results · Report|Kết quả · Báo cáo của ảnh hiện tại
품목 · 사진 등록으로|Product · Photo registration|Về đăng ký sản phẩm · Ảnh
새 탭에서 사진 등록 열기|Open photo registration in a new tab|Mở đăng ký ảnh trong thẻ mới
현재 사진 계속 작업|Continue working on this photo|Tiếp tục ảnh hiện tại
검사 영역 설정|Set inspection areas|Thiết lập vùng kiểm tra
검사 사진|Inspection photos|Ảnh kiểm tra
품번|Part number|Mã sản phẩm
품번 저장|Save part number|Lưu mã sản phẩm
수동 검사 영역 · 원본 좌표|Manual inspection areas · Original coordinates|Vùng kiểm tra thủ công · Tọa độ gốc
검사 사진을 선택하십시오|Select an inspection photo|Chọn ảnh kiểm tra
검사 영역 추가|Add inspection area|Thêm vùng kiểm tra
의심 위치 표시|Mark suspected location|Đánh dấu vị trí nghi ngờ
선택·이동·크기|Select · Move · Resize|Chọn · Di chuyển · Đổi kích thước
파란 점선: 검사할 영역|Blue dashed line: inspection area|Nét đứt xanh: vùng kiểm tra
빨간 실선: 결함 의심 위치|Red solid line: suspected defect location|Nét liền đỏ: vị trí nghi ngờ lỗi
검사 이미지와 검사 영역|Inspection photo and regions|Ảnh và vùng kiểm tra
사진을 등록하고 검사할 영역을 그리십시오.|Register a photo and draw the inspection areas.|Đăng ký ảnh và vẽ vùng kiểm tra.
파란 검사 영역을 저장한 뒤, 영역 안의 의심 위치를 표시하십시오.|Save the blue inspection area, then mark suspected locations inside it.|Lưu vùng kiểm tra màu xanh, rồi đánh dấu vị trí nghi ngờ bên trong.
검사 영역|Inspection area|Vùng kiểm tra
촬영 방향|Photo view|Hướng chụp
좌표 적용|Apply coordinates|Áp dụng tọa độ
검사 영역 저장|Save inspection areas|Lưu vùng kiểm tra
제품·방향 프리셋|Product · View presets|Mẫu sản phẩm · Hướng chụp
프리셋 저장|Save preset|Lưu mẫu
프리셋 적용|Apply preset|Áp dụng mẫu
같은 품번·원본 크기에만 적용합니다.|Applies only to the same part number and original dimensions.|Chỉ áp dụng cho cùng mã sản phẩm và kích thước gốc.
영역 안의 의심 위치|Suspected locations in the area|Vị trí nghi ngờ trong vùng
작업자 관찰 유형|Operator observation type|Loại quan sát của người vận hành
표면 결함 의심|Suspected surface defect|Nghi ngờ lỗi bề mặt
긁힘|Scratch|Vết xước
찍힘|Dent|Vết lõm
버|Burr|Ba via
균열|Crack|Vết nứt
오염|Contamination|Nhiễm bẩn
누락|Missing feature|Thiếu chi tiết
변형|Deformation|Biến dạng
관찰 내용|Observation notes|Nội dung quan sát
검토자|Reviewer|Người kiểm tra
관찰 저장|Save observations|Lưu quan sát
수동 검토|Manual review|Kiểm tra thủ công
검사 영역과 작업자 관찰 내용을 저장하십시오.|Save inspection areas and operator observations.|Lưu vùng kiểm tra và quan sát của người vận hành.
자동 검사 준비 중|Automatic inspection not ready|Kiểm tra tự động chưa sẵn sàng
수동 검사 영역|Manual inspection areas|Vùng kiểm tra thủ công
검사 영역 · 작업자 관찰|Inspection areas · Operator observations|Vùng kiểm tra · Quan sát của người vận hành
Thread 조건부 유형 검토|Thread conditional type review|Đánh giá loại lỗi ren có điều kiện
검토자가 확정한 의심 ROI의 두 유형 비교 · 개발용|Compare two types within a reviewer-confirmed suspected ROI · Development use|So sánh hai loại lỗi trong ROI nghi vấn đã duyệt · Dùng cho phát triển
원본 사진 등록|Register original photo|Đăng ký ảnh gốc
영역 저장|Save area|Lưu vùng
영역 확정|Confirm area|Xác nhận vùng
조건부 유형 분석|Conditional type analysis|Phân tích loại lỗi
이전 결과|Previous results|Kết quả trước
검토자 이름|Reviewer name|Tên người duyệt
영역을 확인하고 명시적으로 확정하세요.|Review and explicitly confirm the area.|Kiểm tra và xác nhận vùng.
확정한 영역을 분석할 수 있습니다.|The confirmed area can be analyzed.|Có thể phân tích vùng đã xác nhận.
확정한 영역을 분석하고 있습니다.|Analyzing the confirmed area.|Đang phân tích vùng đã xác nhận.
조건부 유형 결과|Conditional type result|Kết quả loại lỗi có điều kiện
보고서|Report|Báo cáo
실행 근거|Execution evidence|Bằng chứng thực thi
요청을 완료하지 못했습니다. 현재 상태를 다시 확인하세요.|Request could not be completed. Check the current state.|Không thể hoàn tất yêu cầu. Vui lòng kiểm tra lại trạng thái.
품목 선택|Select product|Sản phẩm
사진 등록|Register photo|Đăng ký ảnh
부위 · 검사|Regions · Inspect|Vùng · Kiểm tra
결과 · 보고서|Results · Report|Kết quả · Báo cáo
검사 부위 제안|Suggested inspection regions|Gợi ý vùng kiểm tra
시연 예시|Demo example|Ví dụ minh họa
두 부위 초안 적용|Apply two-region draft|Áp dụng bản nháp hai vùng
사진의 두 부위를 검토할 수 있도록 준비한 위치 예시입니다. 적용 후 위치와 크기를 조정하고 직접 저장·확정하세요.|Prepared example locations for reviewing two regions. Adjust their positions and sizes, then save and explicitly confirm.|Hai vị trí được chuẩn bị để minh họa việc xem xét ảnh. Điều chỉnh vị trí, kích thước rồi tự lưu và xác nhận.
편집 초안에 적용했습니다. 사진에서 위치를 확인한 후 저장하고 확정하세요.|Applied to the editing draft. Check positions on the photo, then save and confirm.|Đã áp dụng vào bản nháp. Kiểm tra vị trí trên ảnh rồi lưu và xác nhận.
현재 작업 상태에서는 적용할 수 없습니다. 진행 중인 작업이나 저장하지 않은 보고서를 먼저 확인하세요.|Cannot apply in the current state. Check active work or an unsaved report first.|Chưa thể áp dụng trong trạng thái hiện tại. Kiểm tra tác vụ đang chạy hoặc báo cáo chưa lưu.
유형|Type|Loại lỗi
원인|Cause|Nguyên nhân
PDF 내보내기|Export PDF|Xuất PDF
저장|Save|Lưu
취소|Cancel|Hủy
결과|Results|Kết quả
검사|Inspect|Kiểm tra
사진|Photo|Ảnh
작업자|Operator|Người vận hành
기준|Reference|Tham chiếu
정상|Normal|Bình thường
불량|Defect|Lỗi
합격|Pass|Đạt
불합격|Fail|Không đạt
두 부위 이상을 저장·확정한 뒤 원 전체사진 검사를 한 번 실행하거나 검증된 원 분석을 재사용합니다.|Save and confirm at least two regions, then run the original full-photo inspection once or reuse a verified original analysis.|Lưu và xác nhận ít nhất hai vùng; kiểm tra toàn ảnh một lần hoặc dùng lại phân tích gốc đã xác minh.
원 분석은 보존됐습니다. 부위가 바뀌어 현재 보고서로 표시하지 않습니다.|Original analysis preserved. Regions changed, so it is not displayed as the current report.|Phân tích gốc được giữ lại; vùng đã đổi nên không hiển thị là báo cáo hiện tại.
원 분석은 보존됐지만 이 요청의 현재 결과로 표시하지 않습니다.|Original analysis preserved, but it is not displayed as the current result for this request.|Phân tích gốc được giữ lại nhưng không hiển thị là kết quả hiện tại của yêu cầu này.
사진 등록은 새 탭에서 열립니다. 현재 사진·영역·작성 중인 보고서는 이 탭에 유지됩니다. 이 탭을 닫기 전에 영역과 보고서 의견을 저장하세요. 실행 중인 검사는 이 이동으로 취소되지 않습니다.|Photo registration opens in a new tab. This photo, its regions and report draft remain here. Save regions and report notes before closing this tab. Navigation does not cancel an active inspection.|Màn hình đăng ký ảnh mở trong thẻ mới. Ảnh, các vùng và báo cáo đang soạn vẫn ở thẻ này. Lưu vùng và ý kiến báo cáo trước khi đóng thẻ này. Việc chuyển màn hình không hủy yêu cầu kiểm tra đang chạy.
저장된 결과는 기존 “부위 보고서” 버튼에서 여세요. 이 이동 버튼은 검사를 실행하거나 보고서 수정을 저장하지 않습니다.|Open saved results using the Region report button. This navigation does not run an inspection or save report edits.|Mở kết quả đã lưu bằng nút “Báo cáo theo vùng” hiện có. Nút chuyển màn hình này không chạy kiểm tra hoặc lưu nội dung sửa báo cáo.
현재 사진의 전체 영역을 먼저 저장하세요. 아래 작업은 사진에만 적용하는 영역 저장과 별개입니다. 새 기준 저장은 현장 승인을 의미하지 않으며, 저장 후 적용할 버전을 별도로 선택하고 현재 사진의 영역을 확정해야 합니다.|Save the full area of the current photo first. Saving a reference is separate from saving regions for this photo. A new reference does not imply site approval; select its version and confirm the current photo's area separately.|Lưu vùng toàn ảnh hiện tại trước. Lưu tham chiếu khác với lưu vùng riêng cho ảnh này. Tham chiếu mới không có nghĩa đã được phê duyệt tại hiện trường; hãy chọn phiên bản và xác nhận vùng của ảnh hiện tại riêng.
사진을 등록했습니다. 촬영 안내를 불러오지 못했습니다. 원본 사진을 직접 확인하고 기준 선택을 계속할 수 있습니다.|Photo registered. Capture guidance could not be loaded. Review the original photo directly and continue reference selection.|Đã đăng ký ảnh nhưng chưa tải được hướng dẫn chụp. Có thể kiểm tra ảnh gốc trực tiếp rồi tiếp tục chọn tham chiếu.
영역 이름을 입력하고 정면 원본 사진 전체를 한 영역으로 지정하세요.|Enter an area name and use one region covering the full original front-view photo.|Nhập tên vùng và chỉ định đúng một vùng bao trọn ảnh gốc mặt trước.
RGB PNG · 2448 × 2048. 사진에서 영역을 그리거나 위치·크기를 입력하세요.|RGB PNG · 2448 × 2048. Draw an area on the photo or enter its position and size.|PNG RGB · 2448 × 2048. Vẽ vùng trên ảnh hoặc nhập vị trí và kích thước.
검토자 ROI의 정확도와 자동 검출부터의 유형 성능은 아직 평가하지 않았습니다.|Accuracy for reviewer-selected ROIs and end-to-end type performance have not been evaluated.|Chưa đánh giá độ chính xác trên ROI do người duyệt chọn hoặc toàn bộ quy trình phát hiện.
확정 영역|Confirmed area|Vùng đã xác nhận
영역 처리|Area processing|Xử lý vùng ảnh
영상 특징|Image features|Đặc trưng ảnh
유형 모델|Type model|Mô hình loại lỗi
실행 기록|Execution record|Biên bản thực thi
원 분석 근거|Original analysis evidence|Căn cứ phân tích gốc
사진 원본|Original photo|Ảnh gốc
저장한 기준 불러오기|Load saved reference|Tải tham chiếu đã lưu
이전 ROI 불러오기|Load previous ROI|Tải ROI trước
현재 사진에만 적용|Apply to current photo only|Chỉ áp dụng cho ảnh hiện tại
새 기준으로 저장|Save as new reference|Lưu làm tham chiếu mới
사진 선택|Select photo|Chọn ảnh
검사 상태|Inspection status|Trạng thái kiểm tra
검사 완료|Inspection complete|Kiểm tra hoàn tất
검사 중|Inspecting|Đang kiểm tra
검사 취소|Cancel inspection|Hủy kiểm tra
상태 확인|Check status|Kiểm tra trạng thái
다시 확인|Check again|Kiểm tra lại
선택 부위|Selected region|Vùng đã chọn
영역 수|Region count|Số vùng
확정|Confirm|Xác nhận
기준 버전|Reference version|Phiên bản tham chiếu
상세 근거|Detailed evidence|Căn cứ chi tiết
보고서 편집|Edit report|Sửa báo cáo
보고서 저장|Save report|Lưu báo cáo
보고서 열기|Open report|Mở báo cáo
저장 차수|Saved revision|Phiên bản đã lưu
원문|Original source|Nguồn gốc
닫기|Close|Đóng
검사 요약|Inspection summary|Tóm tắt kiểm tra
부위 관찰|Region observations|Quan sát theo vùng
전체사진 판정: 정상 기준 범위|Whole-photo decision: within normal reference range|Kết luận toàn ảnh: trong phạm vi tham chiếu bình thường
선택 부위를 확대 원본과 대조하세요.|Compare the selected region with the enlarged original.|Đối chiếu vùng đã chọn với ảnh gốc phóng to.
대조한 내용을 작업자 검토 의견으로 저장하세요.|Save the comparison as operator review notes.|Lưu nội dung đối chiếu thành ý kiến kiểm tra của người vận hành.
ROI를 수정했다면 다시 확정한 뒤 재검사를 요청하세요.|If the ROI changed, confirm it again before requesting another inspection.|Nếu ROI đã thay đổi, xác nhận lại trước khi yêu cầu kiểm tra lại.
같은 거래처·품목·촬영면의 최근 저장 영역을 선택하세요. 같은 사진 크기도 정합을 보장하지 않습니다. 현재 사진에서 위치·배율을 검토하고 조정·저장한 뒤 별도로 확정하세요.|Select recently saved regions for the same customer, product and photo view. Matching image dimensions do not guarantee alignment. Review position and scale on this photo, adjust and save, then explicitly confirm.|Chọn vùng đã lưu gần đây cho cùng khách hàng, sản phẩm và hướng chụp. Cùng kích thước ảnh không bảo đảm khớp vị trí. Kiểm tra vị trí và tỷ lệ trên ảnh hiện tại, điều chỉnh và lưu, rồi xác nhận riêng.
저장 영역 조회|Find saved regions|Tìm vùng đã lưu
선택한 ROI를 현재 초안으로 불러오기|Load selected ROI into current draft|Tải ROI đã chọn vào bản nháp hiện tại
저장 부위 기준|Saved region reference|Tham chiếu vùng đã lưu
현재 사진에 저장한 여러 부위의 좌표·이름을 별도 기준으로 저장합니다. 원 전체사진 검사 기준이나 현장 승인이 아닙니다. 기존 버전은 보존되며, 불러오기는 별도 선택이고 사진마다 재확정이 필요합니다.|Save the current photo's region coordinates and names as a separate reference. This is not the original full-photo inspection reference or site approval. Existing versions are preserved; loading is a separate choice and each photo requires confirmation again.|Lưu tọa độ và tên các vùng của ảnh hiện tại thành tham chiếu riêng. Đây không phải tham chiếu kiểm tra toàn ảnh gốc hay phê duyệt tại hiện trường. Giữ nguyên phiên bản cũ; việc tải là lựa chọn riêng và mỗi ảnh phải được xác nhận lại.
부위 기준 이름|Region reference name|Tên tham chiếu vùng
새 부위 기준으로 저장|Save as new region reference|Lưu làm tham chiếu vùng mới
선택 부위 기준의 새 버전으로 저장|Save new version of selected region reference|Lưu phiên bản mới của tham chiếu vùng đã chọn
폭(px)|Width (px)|Rộng (px)
높이(px)|Height (px)|Cao (px)
검사 화면 이동|Inspection navigation|Chuyển màn hình kiểm tra
관찰 근거 기록|Observation evidence record|Hồ sơ bằng chứng quan sát
색이 다른 자국의 확인 기록 포함|Include verification records for differently colored marks|Bao gồm hồ sơ xác minh dấu có màu khác
관찰과 확인 절차의 원문|Original observation and verification procedure|Nội dung gốc của quan sát và quy trình xác minh
기존 관찰은 작성자·기록 시각을 유지합니다. 새로 입력하거나 제외한 항목만 바뀝니다.|Existing observations retain their author and recording time. Only newly entered or excluded items change.|Quan sát hiện có giữ nguyên tác giả và thời gian ghi. Chỉ các mục mới nhập hoặc bị loại trừ thay đổi.
보고서 다시 읽기|Reload report|Đọc lại báo cáo
의견·관찰 새 차수 저장|Save notes and observations as new revision|Lưu ý kiến và quan sát thành phiên bản mới
유형 · 원인 · 조치|Type · Cause · Action|Loại lỗi · Nguyên nhân · Hành động
문안 읽기|Read report text|Đọc nội dung
원인·조치 문안 생성|Generate cause and action text|Tạo nội dung nguyên nhân và hành động
생성 상태 확인|Check generation status|Kiểm tra trạng thái tạo
새 문안 취소|Cancel new text generation|Hủy tạo nội dung mới
수정 작업자|Edited by|Người chỉnh sửa
수정 문안 새 차수 저장|Save edited text as new revision|Lưu nội dung đã sửa thành phiên bản mới
유형 없이 처리된 결과의 관찰·확인 문안|Observation and verification text for a result without a classified type|Nội dung quan sát và xác minh cho kết quả chưa phân loại lỗi
저장 결과·보고서|Saved results · Reports|Kết quả và báo cáo
나사산 보고서|Thread report|Báo cáo ren
표면 보고서|Surface report|Báo cáo bề mặt
원 검사 화면에서 검사한 뒤 이 목록에서 결과를 선택하세요.|After inspection on the original inspection screen, select the result from this list.|Sau khi kiểm tra ở giao diện gốc, chọn kết quả trong danh sách này.
검사 진행 단계|Inspection workflow|Các bước kiểm tra
화면 언어|Display language|Ngôn ngữ hiển thị
거래처·작업자·새 이름·실제 사진 출처·허용 사용 범위·기준 분류를 입력하고 현재 사진의 전체 영역을 먼저 저장하세요.|Enter the customer, operator, new name, actual photo source, permitted use and reference category. Save the current photo's full area first.|Nhập khách hàng, người thực hiện, tên mới, nguồn ảnh thực tế, phạm vi sử dụng và phân loại; lưu vùng toàn ảnh hiện tại trước.
새 기준 버전을 저장했습니다. 저장한 버전을 별도로 선택한 뒤 현재 사진의 영역을 저장·확정하세요.|New reference version saved. Select the saved version separately, then save and confirm the current photo's area.|Đã lưu phiên bản tham chiếu mới. Chọn riêng phiên bản đã lưu, sau đó lưu và xác nhận vùng trên ảnh hiện tại.
새 버전 저장에는 선택 기준의 모든 버전 조회가 필요합니다. 현재 목록이 일부만 조회되어 새 버전 저장을 진행할 수 없습니다.|Saving a new version requires all versions of the selected reference. The current list is incomplete, so a new version cannot be saved.|Cần danh sách đầy đủ các phiên bản để lưu phiên bản mới. Danh sách hiện tại chưa đầy đủ nên chưa thể lưu phiên bản mới.
같은 거래처·품목·정면의 기존 기준 버전을 선택하세요.|Select an existing reference version for the same customer, product and front view.|Chọn phiên bản tham chiếu hiện có cho cùng khách hàng, sản phẩm và mặt trước.
기준 저장 결과를 확인하지 못했습니다. 같은 저장을 반복하지 마세요. 기존 기준 조회에서 등록 여부를 확인하세요.|Reference saving could not be confirmed. Do not repeat the save. Find existing references to check whether it was registered.|Chưa xác định được kết quả lưu tham chiếu. Không lặp lại thao tác lưu. Tìm tham chiếu hiện có để kiểm tra kết quả đăng ký.
사진을 등록했습니다. 거래처와 검토 작업자를 입력하고 기존 기준을 조회하세요.|Photo registered. Enter the customer and reviewer, then find existing references.|Đã đăng ký ảnh. Nhập khách hàng và người kiểm tra, sau đó tìm tham chiếu hiện có.
시연 후보 수|Demo candidate count|Số vùng minh họa
후보 초안 적용|Apply candidate draft|Áp dụng vùng gợi ý vào bản nháp
후보 수는 1~32 사이의 정수로 입력하세요.|Enter an integer from 1 to 32.|Nhập số nguyên từ 1 đến 32.
모델 검출이 아닌 작은 국소 위치의 시연 후보입니다. 개수를 선택해 초안에 적용하고, 사진에서 위치·크기를 조정한 뒤 직접 저장·확정하세요. 후보는 불량 판정이 아닙니다.|Small local positions for demonstration, not model detections. Choose a count, apply to the draft, adjust positions and sizes on the photo, then explicitly save and confirm. Candidates are not defect decisions.|Đây là các vị trí cục bộ nhỏ dùng để minh họa, không phải phát hiện của mô hình. Chọn số lượng, áp dụng vào bản nháp, điều chỉnh vị trí và kích thước trên ảnh rồi tự lưu và xác nhận. Vùng gợi ý không phải kết luận lỗi.`;
  const dictionary=new Map();
  for(const line of rows.split('\n')){const [ko,en,vi]=line.split('|');if(!ko||!en||!vi)continue;const entry={ko,en,vi};for(const value of [ko,en,vi])dictionary.set(value,entry);}
  for(const [source,key]of [
    ['저장 결과·보고서 / Kết quả và báo cáo','저장 결과·보고서'],
    ['나사산 보고서 · Báo cáo ren','나사산 보고서'],
    ['표면 보고서 · Báo cáo bề mặt','표면 보고서'],
    ['원 검사 화면에서 검사한 뒤 이 목록에서 결과를 선택하세요. Sau khi kiểm tra ở giao diện gốc, chọn kết quả trong danh sách này.','원 검사 화면에서 검사한 뒤 이 목록에서 결과를 선택하세요.']
  ])dictionary.set(source,dictionary.get(key));
  /* Other presentation modules may register exact reviewed labels; never arbitrary translation. */
  const additions=window.mncDisplayTranslations||[];for(const entry of additions){if(entry.ko&&entry.en&&entry.vi)for(const value of Object.values(entry))dictionary.set(value,entry);}
  function mount(){
    if(document.getElementById('mncDisplayLocale'))return;
    const native=document.getElementById('lang')||document.getElementById('language');
    if(!native)return;
    let locale=native.value==='vi'?'vi':'ko';
    try{const stored=sessionStorage.getItem('mnc-display-locale-v1');if(['ko','vi','en'].includes(stored))locale=stored;}catch(_){}
    const control=document.createElement('select');control.id='mncDisplayLocale';control.setAttribute('aria-label','Display language');
    for(const [code,label]of [['ko','한국어'],['vi','Tiếng Việt'],['en','English']]){const option=document.createElement('option');option.value=code;option.textContent=label;control.append(option);}control.value=locale;
    native.hidden=true;native.setAttribute('aria-hidden','true');native.after(control);
    const snapshots=new Map();let observer,queued=false,changing=false,announcedLocale=null;
    const skipped=node=>{const element=node.nodeType===1?node:node.parentElement;return !element||!!element.closest('script,style,textarea,input,[contenteditable],#mncDisplayLocale,#lang,#language,#worklist,#regions,#findings,#imageTitle,#reportNotes .print-notes,[data-mnc-preserve-text]');};
    function translated(value){const trimmed=value.trim(),entry=dictionary.get(trimmed);if(entry)return value.replace(trimmed,entry[locale]);
      // Exact display templates only; captured numeric strings are preserved.
      const pixels=trimmed.match(/^(?:· 표시 영역 (\d+)픽셀|· Vùng hiển thị (\d+) pixel|· Displayed area (\d+) pixels)$/);
      if(pixels){const n=pixels[1]||pixels[2]||pixels[3],text={ko:`· 표시 영역 ${n}픽셀`,vi:`· Vùng hiển thị ${n} pixel`,en:`· Displayed area ${n} pixels`};return value.replace(trimmed,text[locale]);}
      const revision=trimmed.match(/^ROI v(\d+) · (?:현재 차수|Phiên bản hiện tại|Current revision)$/);
      if(revision){const text={ko:'현재 차수',vi:'Phiên bản hiện tại',en:'Current revision'};return value.replace(trimmed,`ROI v${revision[1]} · ${text[locale]}`);}
      const areaCount=trimmed.match(/^(?:표시 영역\(픽셀\): (\d+)|Vùng hiển thị \(pixel\): (\d+)|Displayed area \(pixels\): (\d+))$/);
      if(areaCount){const n=areaCount[1]||areaCount[2]||areaCount[3],text={ko:`표시 영역(픽셀): ${n}`,vi:`Vùng hiển thị (pixel): ${n}`,en:`Displayed area (pixels): ${n}`};return value.replace(trimmed,text[locale]);}
      const scope=trimmed.match(/^(?:현재 차수|Phiên bản hiện tại|Current revision) · ROI v(\d+) · R(\d+) · (?:전체사진 분석의 위치를 부위별로 표시합니다\. 전체 위치도에 원 분석을 함께 표시합니다\.|Hiển thị vị trí từ phân tích toàn ảnh theo từng vùng\. Hiển thị phân tích gốc trên sơ đồ toàn ảnh\.|Display full-photo analysis locations by region\. The overview includes the original analysis\.)$/);
      if(scope){const prefix={ko:'현재 차수',vi:'Phiên bản hiện tại',en:'Current revision'},text={ko:'전체사진 분석의 위치를 부위별로 표시합니다. 전체 위치도에 원 분석을 함께 표시합니다.',vi:'Hiển thị vị trí từ phân tích toàn ảnh theo từng vùng. Hiển thị phân tích gốc trên sơ đồ toàn ảnh.',en:'Display full-photo analysis locations by region. The overview includes the original analysis.'};return value.replace(trimmed,`${prefix[locale]} · ROI v${scope[1]} · R${scope[2]} · ${text[locale]}`);}
      const authored=trimmed.match(/^(\d+\. .+) · (?:작업자 작성 · 자동 분석 아님|Người vận hành viết · không phải mô hình|Operator notes · Not automatic analysis)$/);
      if(authored){const suffix={ko:'작업자 작성 · 자동 분석 아님',vi:'Người vận hành viết · không phải mô hình',en:'Operator notes · Not automatic analysis'};return value.replace(trimmed,`${authored[1]} · ${suffix[locale]}`);}return null;}
    function apply(){queued=false;if(changing)return;observer?.disconnect();
      const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;
      while((node=walker.nextNode())){if(skipped(node))continue;const old=snapshots.get(node);if(old&&node.nodeValue===old.output)continue;const output=translated(node.nodeValue);if(output!==null&&output!==node.nodeValue){snapshots.set(node,{source:node.nodeValue,output});node.nodeValue=output;}}
      for(const element of document.querySelectorAll('[aria-label],[title],[placeholder],[alt]')){if(element.closest('script,style,[contenteditable],#mncDisplayLocale,#lang,#language,[data-mnc-preserve-text]'))continue;for(const name of ['aria-label','title','placeholder','alt']){if(!element.hasAttribute(name))continue;const value=element.getAttribute(name),output=translated(value);if(output!==null&&output!==value){const key=element;let record=snapshots.get(key);if(!record||!record.attributes)record={attributes:{}};record.attributes[name]={source:value,output};snapshots.set(key,record);element.setAttribute(name,output);}}}
      if(document.documentElement.lang!==locale)document.documentElement.lang=locale;
      control.setAttribute('aria-label',dictionary.get('Display language')[locale]);
      document.body.dataset.mncDisplayLang=locale;document.documentElement.dataset.mncDisplayLang=locale;
      observer?.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['aria-label','title','placeholder','alt']});
      if(announcedLocale!==locale){announcedLocale=locale;window.dispatchEvent(new CustomEvent('mnc-display-language-change',{detail:{locale,language:locale,backendLocale:native.value}}));}
    }
    function choose(initial=false){changing=true;observer?.disconnect();
      for(const [node,record]of snapshots){if(!node.isConnected)continue;if(record.attributes){for(const [name,value]of Object.entries(record.attributes))if(node.getAttribute(name)===value.output)node.setAttribute(name,value.source);}else if(node.nodeValue===record.output)node.nodeValue=record.source;}snapshots.clear();
      locale=control.value;try{sessionStorage.setItem('mnc-display-locale-v1',locale);}catch(_){}
      const backend=locale==='vi'?'vi':'ko',backendChanged=native.value!==backend;native.value=backend;
      // Initial async state may still be null. Existing controllers read this
      // value when their own load completes; never invoke an early render.
      // English display with an already-Korean backend needs no native event.
      if(!initial&&backendChanged)native.dispatchEvent(new Event('change',{bubbles:true}));
      changing=false;apply();
    }
    observer=new MutationObserver(()=>{if(!queued&&!changing){queued=true;queueMicrotask(apply);}});
    window.mncRegisterDisplayTranslations=entries=>{for(const entry of entries){if(entry.ko&&entry.en&&entry.vi)for(const value of Object.values(entry))dictionary.set(value,entry);}apply();};
    control.addEventListener('change',()=>choose(false));
    native.addEventListener('change',()=>{if(!changing){locale=native.value==='vi'?'vi':'ko';control.value=locale;apply();}});
    window.mncDisplayI18nAudit=()=>{const missing=new Set(),walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let node;while((node=walker.nextNode()))if(!skipped(node)&&/[가-힣]/.test(node.nodeValue)&&node.nodeValue.trim()&&!dictionary.has(node.nodeValue.trim()))missing.add(node.nodeValue.trim());return{locale,backend_locale:native.value,unmapped_korean:[...missing],dictionary_entries:dictionary.size,operator_values_translated:false};};
    window.addEventListener('pagehide',()=>{observer.disconnect();snapshots.clear();},{once:true});choose(true);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();

/* Exact display labels only; no network, saved text changes, generation or export calls. */
(() => {
  'use strict';
  if (window.__mncReportEnglishV1) return;
  window.__mncReportEnglishV1 = true;
  const labels = {
    title:'Original inspection and report',read:'Read report',generate:'Generate report text',
    status:'Check generation status',cancel:'Cancel new text',save:'Save edited text',
    authorLabel:'Operator',versionLabel:'Report revision',saved:'Read saved revision',
    originalLink:'Original inspection screen'
  };
  const originals = new WeakMap();
  const root = document.getElementById('profileReport');
  if (!root) return;
  const notice = document.createElement('p');
  notice.id = 'mncReportEnglishNotice';
  notice.className = 'mnc-report-caption';
  notice.hidden = true;
  notice.textContent = 'English interface. Saved descriptions and operator-written text remain in their original language. The existing PDF download keeps its original language.';
  root.insertBefore(notice,document.getElementById('originalSummary') || root.firstChild);
  const english = () => document.body.dataset.mncDisplayLang === 'en' || document.documentElement.dataset.mncDisplayLang === 'en';
  let applying = false;
  function update() {
    if (applying) return;
    applying = true;
    const en = english();
    for (const [id,text] of Object.entries(labels)) {
      const node = document.getElementById(id);
      if (!node) continue;
      if (en) {
        if (node.textContent !== text) { originals.set(node,node.textContent); node.textContent = text; }
      } else if (originals.has(node)) {
        node.textContent = originals.get(node); originals.delete(node);
      }
    }
    notice.hidden = !en;
    applying = false;
  }
  let scheduled = false;
  const schedule = () => { if (!scheduled) { scheduled = true; queueMicrotask(() => { scheduled = false; update(); }); } };
  new MutationObserver(schedule).observe(root,{subtree:true,childList:true,characterData:true});
  new MutationObserver(schedule).observe(document.body,{attributes:true,attributeFilter:['data-mnc-display-lang']});
  new MutationObserver(schedule).observe(document.documentElement,{attributes:true,attributeFilter:['data-mnc-display-lang']});
  window.addEventListener('mnc-display-language-change',schedule);
  update();
})();

/* English named-report PDF only. Existing KO/VI handlers and saved data stay intact. */
(()=>{'use strict';
 const main=document.querySelector('main[data-photo]'),panel=document.getElementById('reportPanel');
 const button=document.getElementById('savedRnPDFV1'),status=document.getElementById('savedRnPDFStatusV1');
 if(!main||!panel||!button||!status)return;
 const uuid=/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/;
 let busy=false,ended=false,viewEpoch=0;
 main.addEventListener('input',()=>{++viewEpoch;},true);
 main.addEventListener('change',()=>{++viewEpoch;},true);
 window.addEventListener('mnc-display-language-change',()=>{++viewEpoch;});
 const selected=()=>{
  const photo=main.dataset.photo,mapping=document.getElementById('history')?.value;
  const revision=document.getElementById('reportVersions')?.value;
  const editable=document.getElementById('print');
  if(!uuid.test(photo||'')||!uuid.test(mapping||'')||!/^\d{1,7}$/.test(revision||'')||
     Number(revision)<1||Number(revision)>1000000||panel.hidden||!editable||editable.disabled)return null;
  return {photo,mapping,revision:Number(revision),scope:document.getElementById('reportScope')?.textContent||''};
 };
 const key=b=>b?JSON.stringify(b):'';
 button.addEventListener('click',async event=>{
  if(busy){event.preventDefault();event.stopImmediatePropagation();return;}
  if(document.documentElement.dataset.mncDisplayLang!=='en')return;
  event.preventDefault();event.stopImmediatePropagation();
  if(busy||ended)return;
  const binding=selected();if(!binding)return;const startedEpoch=viewEpoch;
  busy=true;button.setAttribute('aria-busy','true');
  status.textContent='Preparing the English PDF of the selected saved revision…';
  try{
   const response=await fetch('/operator-english-pdf/'+binding.photo+'/'+binding.mapping+'/'+binding.revision,{cache:'no-store'});
   if(!response.ok||response.headers.get('Content-Type')?.split(';')[0]!=='application/pdf')throw Error('English_PDF_unavailable');
   const blob=await response.blob();
   if(ended||viewEpoch!==startedEpoch||document.documentElement.dataset.mncDisplayLang!=='en'||key(selected())!==key(binding)){
    status.textContent='The view changed. This PDF was not downloaded; select the saved revision again.';return;
   }
   const url=URL.createObjectURL(blob),link=document.createElement('a');
   link.href=url;link.download='MNC-report-R'+binding.revision+'-en.pdf';link.hidden=true;
   document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
   status.textContent='English PDF downloaded. Original operator-written text is preserved.';
  }catch(_){if(!ended)status.textContent='English PDF could not be verified. The saved report is unchanged; no automatic retry was made.';}
  finally{busy=false;button.removeAttribute('aria-busy');}
 },true);
 window.addEventListener('pagehide',()=>{ended=true;},{once:true});
})();
