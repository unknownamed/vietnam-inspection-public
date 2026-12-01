/* Local operator console. Models and research jobs require an explicit authorized action. */
const $ = (id) => document.getElementById(id);
const dictionaries = {
  ko: {
    skip:"본문으로 이동", brandSub:"부품 검사 시스템", mainNav:"주 메뉴", inspection:"검사 작업", research:"개발 관리", workspace:"검토 작업공간", language:"표시 언어", workOrder:"작업 목록", inspectionQueue:"검사 대기열", newInspection:"사진 등록", searchPlaceholder:"품번 · 파일명 검색", recentInspections:"최근 등록", refresh:"새로고침", originalPreserved:"검사 이미지 보존", inspectionImage:"검사 이미지", inspectionWorkspace:"검사 작업", selectImage:"검사할 사진을 등록하세요", drawHint:"이미지 위를 드래그해 의심 영역을 지정합니다", addRegion:"영역 지정", zoom:"확대", fit:"화면 맞춤", emptyTitle:"사진 한 장에서 검토를 시작합니다", emptyDescription:"부품 사진을 등록하고 검사 영역을 확인하세요.", selectFile:"사진 선택", imageAwaiting:"이미지 등록 대기", analysisPaused:"자동 분석 준비 중", manualAvailable:"사진 등록과 작업자 검토를 사용할 수 있습니다.", analyze:"사진 분석", analysisFlow:"분석 흐름", reviewHistory:"검토 이력", openReport:"검사 보고서", reviewPanel:"검사 검토", suspectedRegions:"의심 영역", regionReview:"영역 검토", deleteRegion:"영역 삭제", regionCrop:"선택한 영역 확대", defectType:"결함 유형", confidence:"신뢰도", observation:"관찰 내용", observationPlaceholder:"사진에서 확인한 특징을 기록하세요.", judgmentEvidence:"판정 근거", causeCandidates:"원인 후보", recommendedActions:"조치 권고", operatorReview:"작업자 판정", decision:"검토 판정", decision_pending:"검토 중", decision_ok:"양품", decision_ng:"부적합", decision_hold:"보류", reviewer:"검토자", reviewerPlaceholder:"검토자 이름", reviewNote:"검토 의견", reviewNotePlaceholder:"필요한 검토 의견을 기록하세요.", saveReview:"검토 저장", researchOverview:"자율 개선 현황", researchDescription:"실험 진행과 검증 결과를 확인합니다.", researchPaused:"실행 보류", waitingExecution:"실행 대기", researchPausedDescription:"모델 실행과 개선 실험은 현재 보류되어 있습니다.", experimentCount:"등록 실험", completedCount:"완료 실험", tokensUsed:"누적 토큰", verifiedMetrics:"검증 성능", recentEvents:"최근 진행", noExperiments:"등록된 실험 이력이 없습니다.", qualityInspection:"품질 검사", ready:"검토 준비", registerInspection:"검사 작업 등록", close:"닫기", selectInspectionImage:"검사 사진 선택", dropImage:"파일을 끌어놓거나 선택하세요.", partNumber:"품번", productFamily:"제품군", process:"공정", operator:"등록자", cancel:"취소", register:"등록", noInspections:"등록된 검사 작업이 없습니다.", noSearchResults:"검색 결과가 없습니다.", noRegionsSelected:"검사 사진을 먼저 선택하세요.", noRegions:"확인할 영역을 이미지에 지정하세요.", registered:"등록 완료", analyzed:"분석 완료", reviewed:"검토 완료", origin_operator:"작업자 지정", origin_model:"모델 검출", unsaved:"저장 전 변경", saved:"저장 완료", registeredToast:"검사 사진을 등록했습니다.", savedToast:"검토 내용을 저장했습니다.", regionDeleted:"의심 영역을 삭제했습니다.", regionAdded:"의심 영역을 추가했습니다.", regionLabel:"영역 {number}", regionCount:"의심 영역 {count}개", source:"참고 자료", discardChanges:"저장하지 않은 변경사항이 있습니다. 변경을 취소하고 이동하시겠습니까?", deleteConfirm:"선택한 의심 영역을 삭제하시겠습니까?", reportUnsaved:"저장 전 변경은 보고서에 포함되지 않습니다. 저장된 보고서를 여시겠습니까?", requireReviewer:"검토자 이름을 입력하세요.", ngNeedsRegion:"부적합 판정에는 의심 영역을 지정하세요.", okNeedsNoRegions:"양품 판정 전 의심 영역을 검토하고 삭제하세요.", conflict:"다른 검토에서 내용이 변경되었습니다. 최신 내용을 불러오시겠습니까? 저장하지 않은 변경은 취소됩니다.", conflictKept:"변경 내용을 유지했습니다. 최신 기록을 확인한 후 다시 검토하세요.", requestError:"요청을 완료하지 못했습니다. 잠시 후 다시 확인하세요.", networkError:"작업공간에 연결할 수 없습니다. 연결 상태를 확인하세요.", inputError:"입력 항목과 검토 내용을 확인하세요.", imageError:"PNG 또는 JPG 사진을 선택하세요.", imageSizeError:"사진은 40MB 이하로 등록하세요.", forbiddenError:"요청을 처리할 수 없습니다. 작업공간 주소를 확인하세요.", notFoundError:"검사 기록을 찾을 수 없습니다. 목록을 새로고침하세요.", analysisError:"사진 분석을 완료하지 못했습니다. 다시 확인하세요.", pausedError:"자동 분석은 현재 보류되어 있습니다.", busy:"처리 중", imageLoadError:"검사 이미지를 불러오지 못했습니다.", loading:"불러오는 중", analyzing:"분석 중", analysisReady:"자동 분석 가능", analysisReadyDescription:"분석 결과를 확인한 후 작업자 판정을 저장하세요.", noHistory:"등록된 검토 이력이 없습니다.", history_registered:"사진 등록", history_reviewed:"검토 저장", history_analyzed:"사진 분석", history_review:"검토 저장", history_analysis:"사진 분석", history_created:"사진 등록", revision:"검토 버전", inputImage:"입력 이미지", analysisResult:"영역 검토 결과", referenceEvidence:"참조 근거", operatorConfirmation:"작업자 검토", manualAnalysis:"작업자가 지정한 영역 {count}개", modelAnalysis:"모델 검출 영역 {count}개", referenceCount:"참조 자료 {count}건", reviewNotSaved:"검토 대기", savedVersion:"저장 버전 {revision}", coordinateRegion:"좌표로 영역 지정", coordinateHelp:"이미지 왼쪽 위를 기준으로 위치와 크기를 입력하세요.", xPosition:"가로 위치 (%)", yPosition:"세로 위치 (%)", regionWidth:"너비 (%)", regionHeight:"높이 (%)", invalidCoordinates:"영역의 위치와 크기가 이미지 범위를 벗어났습니다.", unspecified:"미지정", unclassified:"미분류", defect_scratch:"스크래치", defect_dent:"찍힘", defect_burr:"버", defect_contamination:"이물·오염", defect_crack:"균열", defect_missing:"누락", defect_deformation:"변형", defect_other:"기타", family_bracket:"브래킷", family_housing:"하우징", family_cover:"커버", family_frame:"프레임", family_other:"기타", recall:"검출률", false_positive_rate:"정상 오탐률", precision:"정밀도", f1:"F1", iou:"영역 일치도", researchState_paused:"실행 보류", researchState_running:"실행 중", researchState_completed:"완료", researchState_failed:"중단", phase_idle:"실행 대기", phase_paused:"실행 대기", phase_planned:"실험 계획", phase_evaluation:"성능 평가", phase_diagnosis:"실패 분석", phase_planning:"개선 계획", phase_modification:"개선 검증", phase_training:"모델 학습", phase_reevaluation:"재평가", phase_completed:"검증 완료", phase_blocked:"점검 대기", noEventDetails:"진행 기록", event_planned:"실험 계획 등록", event_completed:"실험 완료", event_failed:"실험 중단", event_paused:"실행 보류", event_started:"실험 시작", event_result_recorded:"검증 결과 등록", details:"상세 보기"
  },
  vi: {
    skip:"Chuyển đến nội dung", brandSub:"Hệ thống kiểm tra linh kiện", mainNav:"Điều hướng chính", inspection:"Kiểm tra", research:"Quản lý phát triển", workspace:"Không gian kiểm duyệt", language:"Ngôn ngữ hiển thị", workOrder:"Danh sách công việc", inspectionQueue:"Hàng đợi kiểm tra", newInspection:"Đăng ký ảnh", searchPlaceholder:"Tìm mã chi tiết · tên tệp", recentInspections:"Đăng ký gần đây", refresh:"Làm mới", originalPreserved:"Lưu giữ ảnh kiểm tra", inspectionImage:"Ảnh kiểm tra", inspectionWorkspace:"Công việc kiểm tra", selectImage:"Đăng ký ảnh để kiểm tra", drawHint:"Kéo trên ảnh để xác định vùng nghi ngờ", addRegion:"Chọn vùng", zoom:"Phóng to", fit:"Vừa màn hình", emptyTitle:"Bắt đầu kiểm tra từ một ảnh", emptyDescription:"Đăng ký ảnh linh kiện và kiểm tra vùng nghi ngờ.", selectFile:"Chọn ảnh", imageAwaiting:"Chờ đăng ký ảnh", analysisPaused:"Đang chuẩn bị phân tích tự động", manualAvailable:"Có thể đăng ký ảnh và kiểm tra thủ công.", analyze:"Phân tích ảnh", analysisFlow:"Luồng phân tích", reviewHistory:"Lịch sử kiểm duyệt", openReport:"Báo cáo kiểm tra", reviewPanel:"Kiểm duyệt kết quả", suspectedRegions:"Vùng nghi ngờ", regionReview:"Kiểm tra vùng", deleteRegion:"Xóa vùng", regionCrop:"Ảnh phóng to vùng đã chọn", defectType:"Loại khuyết tật", confidence:"Độ tin cậy", observation:"Đặc điểm quan sát", observationPlaceholder:"Ghi đặc điểm quan sát được trên ảnh.", judgmentEvidence:"Căn cứ đánh giá", causeCandidates:"Nguyên nhân có thể", recommendedActions:"Khuyến nghị xử lý", operatorReview:"Đánh giá của người kiểm tra", decision:"Kết luận kiểm tra", decision_pending:"Đang xét", decision_ok:"Đạt", decision_ng:"Không đạt", decision_hold:"Tạm giữ", reviewer:"Người kiểm tra", reviewerPlaceholder:"Họ tên người kiểm tra", reviewNote:"Ý kiến kiểm tra", reviewNotePlaceholder:"Ghi ý kiến kiểm tra nếu cần.", saveReview:"Lưu kiểm duyệt", researchOverview:"Tiến độ cải thiện tự động", researchDescription:"Theo dõi thử nghiệm và kết quả xác minh.", researchPaused:"Tạm dừng thực thi", waitingExecution:"Chờ thực thi", researchPausedDescription:"Phân tích mô hình và thử nghiệm cải thiện đang tạm dừng.", experimentCount:"Thử nghiệm đăng ký", completedCount:"Thử nghiệm hoàn tất", tokensUsed:"Token đã dùng", verifiedMetrics:"Hiệu năng đã xác minh", recentEvents:"Tiến độ gần đây", noExperiments:"Chưa có lịch sử thử nghiệm.", qualityInspection:"Kiểm tra chất lượng", ready:"Sẵn sàng kiểm duyệt", registerInspection:"Đăng ký công việc kiểm tra", close:"Đóng", selectInspectionImage:"Chọn ảnh kiểm tra", dropImage:"Kéo thả hoặc chọn tệp ảnh.", partNumber:"Mã chi tiết", productFamily:"Nhóm sản phẩm", process:"Công đoạn", operator:"Người đăng ký", cancel:"Hủy", register:"Đăng ký", noInspections:"Chưa có công việc kiểm tra.", noSearchResults:"Không có kết quả tìm kiếm.", noRegionsSelected:"Chọn ảnh kiểm tra trước.", noRegions:"Xác định vùng cần kiểm tra trên ảnh.", registered:"Đã đăng ký", analyzed:"Đã phân tích", reviewed:"Đã kiểm duyệt", origin_operator:"Người kiểm tra chọn", origin_model:"Mô hình phát hiện", unsaved:"Chưa lưu thay đổi", saved:"Đã lưu", registeredToast:"Đã đăng ký ảnh kiểm tra.", savedToast:"Đã lưu nội dung kiểm duyệt.", regionDeleted:"Đã xóa vùng nghi ngờ.", regionAdded:"Đã thêm vùng nghi ngờ.", regionLabel:"Vùng {number}", regionCount:"{count} vùng nghi ngờ", source:"Tài liệu tham khảo", discardChanges:"Có thay đổi chưa lưu. Hủy thay đổi và chuyển công việc?", deleteConfirm:"Xóa vùng nghi ngờ đã chọn?", reportUnsaved:"Báo cáo không bao gồm thay đổi chưa lưu. Mở báo cáo đã lưu?", requireReviewer:"Nhập họ tên người kiểm tra.", ngNeedsRegion:"Cần xác định vùng nghi ngờ trước khi kết luận không đạt.", okNeedsNoRegions:"Kiểm tra và xóa vùng nghi ngờ trước khi kết luận đạt.", conflict:"Nội dung đã được người khác cập nhật. Tải bản mới nhất? Thay đổi chưa lưu sẽ bị hủy.", conflictKept:"Đã giữ thay đổi. Kiểm tra bản mới nhất trước khi kiểm duyệt lại.", requestError:"Không thể hoàn tất yêu cầu. Vui lòng thử lại.", networkError:"Không thể kết nối không gian làm việc. Kiểm tra kết nối.", inputError:"Kiểm tra các trường nhập và nội dung kiểm duyệt.", imageError:"Chọn ảnh PNG hoặc JPG.", imageSizeError:"Đăng ký ảnh không quá 40MB.", forbiddenError:"Không thể xử lý yêu cầu. Kiểm tra địa chỉ không gian làm việc.", notFoundError:"Không tìm thấy bản ghi. Làm mới danh sách kiểm tra.", analysisError:"Không thể hoàn tất phân tích ảnh. Vui lòng kiểm tra lại.", pausedError:"Phân tích tự động đang tạm dừng.", busy:"Đang xử lý", imageLoadError:"Không thể tải ảnh kiểm tra.", loading:"Đang tải", analyzing:"Đang phân tích", analysisReady:"Sẵn sàng phân tích tự động", analysisReadyDescription:"Kiểm tra kết quả phân tích trước khi lưu đánh giá.", noHistory:"Chưa có lịch sử kiểm duyệt.", history_registered:"Đăng ký ảnh", history_reviewed:"Lưu kiểm duyệt", history_analyzed:"Phân tích ảnh", history_review:"Lưu kiểm duyệt", history_analysis:"Phân tích ảnh", history_created:"Đăng ký ảnh", revision:"Phiên bản kiểm duyệt", inputImage:"Ảnh đầu vào", analysisResult:"Kết quả kiểm tra vùng", referenceEvidence:"Căn cứ tham khảo", operatorConfirmation:"Kiểm duyệt của người kiểm tra", manualAnalysis:"{count} vùng do người kiểm tra chọn", modelAnalysis:"{count} vùng do mô hình phát hiện", referenceCount:"{count} tài liệu tham khảo", reviewNotSaved:"Chờ kiểm duyệt", savedVersion:"Phiên bản đã lưu {revision}", coordinateRegion:"Chọn vùng bằng tọa độ", coordinateHelp:"Nhập vị trí và kích thước tính từ góc trên bên trái ảnh.", xPosition:"Vị trí ngang (%)", yPosition:"Vị trí dọc (%)", regionWidth:"Chiều rộng (%)", regionHeight:"Chiều cao (%)", invalidCoordinates:"Vị trí hoặc kích thước vùng vượt ngoài ảnh.", unspecified:"Chưa xác định", unclassified:"Chưa phân loại", defect_scratch:"Vết xước", defect_dent:"Vết lõm", defect_burr:"Ba via", defect_contamination:"Dị vật · Bẩn bề mặt", defect_crack:"Vết nứt", defect_missing:"Thiếu chi tiết", defect_deformation:"Biến dạng", defect_other:"Khác", family_bracket:"Giá đỡ", family_housing:"Vỏ chi tiết", family_cover:"Nắp", family_frame:"Khung", family_other:"Khác", recall:"Tỷ lệ phát hiện", false_positive_rate:"Tỷ lệ báo lỗi giả", precision:"Độ chính xác dương", f1:"F1", iou:"Độ trùng khớp vùng", researchState_paused:"Tạm dừng thực thi", researchState_running:"Đang thực thi", researchState_completed:"Hoàn tất", researchState_failed:"Đã dừng", phase_idle:"Chờ thực thi", phase_paused:"Chờ thực thi", phase_planned:"Kế hoạch thử nghiệm", phase_evaluation:"Đánh giá hiệu năng", phase_diagnosis:"Phân tích lỗi", phase_planning:"Lập kế hoạch cải thiện", phase_modification:"Xác minh cải thiện", phase_training:"Huấn luyện mô hình", phase_reevaluation:"Đánh giá lại", phase_completed:"Đã xác minh", phase_blocked:"Chờ kiểm tra", noEventDetails:"Ghi nhận tiến độ", event_planned:"Đã đăng ký kế hoạch", event_completed:"Thử nghiệm hoàn tất", event_failed:"Thử nghiệm đã dừng", event_paused:"Tạm dừng thực thi", event_started:"Bắt đầu thử nghiệm", event_result_recorded:"Đã ghi kết quả xác minh", details:"Xem chi tiết"
  }
};
Object.assign(dictionaries.ko, {researchState_idle:"대기",researchState_blocked:"점검 대기",phase_experiment:"실험 검증",reason_user_paused:"개선 실험이 일시 중단되었습니다.",reason_pause_requested:"진행 중인 실험의 중단을 요청했습니다.",reason_planner_not_connected:"개선 계획 기능을 준비하고 있습니다.",reason_runner_not_connected:"실험 실행 기능을 준비하고 있습니다.",reason_iteration_completed:"이전 실험의 결과를 저장했습니다.",reason_reconciliation_required:"실험 상태를 확인해야 합니다.",event_user_paused:"실행 일시 중단",event_start_requested:"실행 요청 등록",event_plan_accepted:"개선 계획 채택",event_experiment_started:"실험 시작",event_cycle_already_active:"진행 중인 실험 확인",event_reconciliation_required:"실험 상태 점검",event_planner_not_connected:"개선 계획 연결 대기",event_runner_not_connected:"실험 실행 연결 대기",event_planner_exception:"개선 계획 점검 필요",event_runner_exception:"실험 실행 점검 필요",event_adapter_exception:"연결 기능 점검 필요"});
Object.assign(dictionaries.vi, {researchState_idle:"Chờ",researchState_blocked:"Chờ kiểm tra",phase_experiment:"Xác minh thử nghiệm",reason_user_paused:"Thử nghiệm cải thiện đã tạm dừng.",reason_pause_requested:"Đã yêu cầu dừng thử nghiệm đang chạy.",reason_planner_not_connected:"Đang chuẩn bị chức năng lập kế hoạch cải thiện.",reason_runner_not_connected:"Đang chuẩn bị chức năng thực thi thử nghiệm.",reason_iteration_completed:"Đã lưu kết quả thử nghiệm trước.",reason_reconciliation_required:"Cần kiểm tra trạng thái thử nghiệm.",event_user_paused:"Đã tạm dừng thực thi",event_start_requested:"Đã ghi yêu cầu thực thi",event_plan_accepted:"Đã chọn kế hoạch cải thiện",event_experiment_started:"Bắt đầu thử nghiệm",event_cycle_already_active:"Đã xác nhận thử nghiệm đang chạy",event_reconciliation_required:"Kiểm tra trạng thái thử nghiệm",event_planner_not_connected:"Chờ kết nối lập kế hoạch",event_runner_not_connected:"Chờ kết nối thực thi",event_planner_exception:"Cần kiểm tra lập kế hoạch",event_runner_exception:"Cần kiểm tra thực thi thử nghiệm",event_adapter_exception:"Cần kiểm tra chức năng kết nối"});

Object.assign(dictionaries.ko, {material:"소재 분류",evidenceDetails:"상세 근거"});
Object.assign(dictionaries.vi, {material:"Phân loại vật liệu",evidenceDetails:"Chi tiết căn cứ"});
Object.assign(dictionaries.ko, {analysisOutsideScope:"선택한 제품군은 자동 분석 검증 범위에 포함되지 않습니다."});
Object.assign(dictionaries.vi, {analysisOutsideScope:"Nhóm sản phẩm đã chọn nằm ngoài phạm vi kiểm chứng phân tích tự động."});
Object.assign(dictionaries.ko, {reason_runner_not_ready:"실험 실행 조건을 확인해야 합니다.",event_runner_not_ready:"실험 실행 조건 점검"});
Object.assign(dictionaries.vi, {reason_runner_not_ready:"Cần kiểm tra điều kiện thực thi thử nghiệm.",event_runner_not_ready:"Kiểm tra điều kiện thực thi thử nghiệm"});
Object.assign(dictionaries.ko, {developmentTargets:"개발 목표",developmentTargetsDescription:"개발 단계 검증 기준",defectRecallTarget:"불량 검출률",normalFprTarget:"정상 오탐률"});
Object.assign(dictionaries.vi, {developmentTargets:"Mục tiêu phát triển",developmentTargetsDescription:"Tiêu chí đánh giá trong giai đoạn phát triển.",defectRecallTarget:"Tỷ lệ phát hiện lỗi",normalFprTarget:"Tỷ lệ báo lỗi nhầm ảnh đạt"});
Object.assign(dictionaries.ko, {verifiedMetrics:"개발 검증 결과",location_recall:"위치 검출률",location_precision:"위치 정밀도",type_macro_f1:"유형 Macro F1",mean_iou:"평균 IoU"});
Object.assign(dictionaries.vi, {verifiedMetrics:"Kết quả xác minh phát triển",location_recall:"Tỷ lệ phát hiện vị trí",location_precision:"Độ chính xác vị trí",type_macro_f1:"Macro F1 loại lỗi",mean_iou:"IoU trung bình"});
Object.assign(dictionaries.ko, {researchControls:"개선 실행",startResearch:"개선 시작",resumeResearch:"재개",pauseResearch:"일시 중단",cancelResearch:"실행 취소",researchRun:"실행 ID",researchStopping:"중단·정리 중",reason_research_service_not_connected:"개선 실행 기능이 연결되지 않았습니다.",reason_research_cancellation_not_connected:"실행 중단·정리 기능을 확인해야 합니다.",reason_research_provider_not_ready:"개선 실행 조건을 확인해야 합니다.",reason_research_service_cleanup_unverified:"실행 자원의 정리를 확인해야 합니다.",reason_research_cancellation_timeout:"중단 확인 시간이 초과되었습니다. 실행 상태를 점검하십시오.",reason_research_reconciliation_required:"이전 실행과 비용·정리 기록을 점검해야 합니다.",reason_user_cancelled:"개선 실행을 취소했습니다.",reason_loop_finished:"개선 회차를 저장했습니다."});
Object.assign(dictionaries.vi, {researchControls:"Thực thi cải thiện",startResearch:"Bắt đầu cải thiện",resumeResearch:"Tiếp tục",pauseResearch:"Tạm dừng",cancelResearch:"Hủy thực thi",researchRun:"Mã thực thi",researchStopping:"Đang dừng và dọn tài nguyên",reason_research_service_not_connected:"Chưa kết nối chức năng thực thi cải thiện.",reason_research_cancellation_not_connected:"Cần kiểm tra chức năng dừng và dọn tài nguyên.",reason_research_provider_not_ready:"Cần kiểm tra điều kiện thực thi cải thiện.",reason_research_service_cleanup_unverified:"Cần xác minh việc dọn tài nguyên thực thi.",reason_research_cancellation_timeout:"Quá thời gian xác nhận dừng. Kiểm tra trạng thái thực thi.",reason_research_reconciliation_required:"Cần kiểm tra thực thi trước, chi phí và dọn tài nguyên.",reason_user_cancelled:"Đã hủy thực thi cải thiện.",reason_loop_finished:"Đã lưu chu kỳ cải thiện."});
Object.assign(dictionaries.ko, {reviewedPipeline:"모델 개발 기록",plannerTokens:"계획기 토큰",pipelineActive:"학습 실행 중 · 진행 기록 조회",pipelinePaused:"학습 재개 대기",pipelineBlocked:"학습 기록 점검 대기",pipelineCompleteRecorded:"학습 완료 기록 · DEV 검증 대기",pipelineUnavailable:"개발 기록 확인 대기",pipelineRun:"학습 실행",pipelineWall:"종료된 학습 시간",pipelineMigration:"검증된 이관 시간",pipelineUpdates:"저장된 업데이트",pipelineExposures:"이관된 학습 노출",pipelineSeconds:"{value}초",pipelineNote:"학습 시간과 계획기 토큰은 별도 기록입니다. 전체 DEV 검증 전 성능은 미확정입니다.",pipelineUnknownCost:"일부 시간 기록 미확인",pipelineProfile:"고정 프로파일",pipelineRegisteredCycles:"하네스 등록 회차",pipelineVerifiedCycles:"하네스 검증 완료",pipelineRecoveryActive:"자원 검증 중",pipelineRecoveryPhase:"학습 복구 검증",pipelineObservedReason:"학습 기록을 조회합니다. 검증된 체크포인트와 비용 이력을 보존합니다.",pipelineActiveCostPending:"진행 중인 학습 시간은 종료 후 기록됩니다."});
Object.assign(dictionaries.vi, {reviewedPipeline:"Hồ sơ phát triển mô hình",plannerTokens:"Token lập kế hoạch",pipelineActive:"Đang huấn luyện · Theo dõi hồ sơ",pipelinePaused:"Chờ tiếp tục huấn luyện",pipelineBlocked:"Chờ kiểm tra hồ sơ huấn luyện",pipelineCompleteRecorded:"Đã ghi nhận huấn luyện · Chờ xác minh DEV",pipelineUnavailable:"Chờ xác minh hồ sơ phát triển",pipelineRun:"Phiên huấn luyện",pipelineWall:"Thời gian huấn luyện đã kết thúc",pipelineMigration:"Thời gian chuyển trạng thái đã xác minh",pipelineUpdates:"Số cập nhật đã lưu",pipelineExposures:"Lượt ảnh huấn luyện đã chuyển",pipelineSeconds:"{value} giây",pipelineNote:"Thời gian huấn luyện và token lập kế hoạch được ghi riêng. Hiệu năng chưa được xác nhận trước khi hoàn tất DEV.",pipelineUnknownCost:"Một phần thời gian chưa được xác minh",pipelineProfile:"Hồ sơ cố định",pipelineRegisteredCycles:"Chu kỳ đã đăng ký trong hệ thống",pipelineVerifiedCycles:"Chu kỳ đã xác minh",pipelineRecoveryActive:"Đang xác minh tài nguyên",pipelineRecoveryPhase:"Xác minh phục hồi huấn luyện",pipelineObservedReason:"Theo dõi hồ sơ huấn luyện, giữ nguyên checkpoint đã xác minh và lịch sử chi phí.",pipelineActiveCostPending:"Thời gian huấn luyện đang chạy được ghi khi kết thúc."});
function remember(key, value) { try { localStorage.setItem(`mnc.${key}`, value); } catch { /* Storage is optional. */ } }
function recalled(key) { try { return localStorage.getItem(`mnc.${key}`); } catch { return null; } }
const state = {language:recalled("language") === "vi" ? "vi" : "ko", config:null, items:[], current:null, draft:[], selected:null, dirty:false, busy:false, draw:false, dragging:null, zoom:1, file:null, research:null, researchBusy:false, researchTimer:null, toastTimer:null, selectionRequest:0};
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
    const key = ({403:"forbiddenError",404:"notFoundError",409:"conflict",413:"imageSizeError",415:"imageError",422:"inputError",423:"pausedError",502:"analysisError"})[response.status] || "requestError";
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
  renderOptions(); renderList(); renderCurrent(false); renderResearch();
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
async function refreshResearch() {
  clearTimeout(state.researchTimer);
  state.research = await request("/api/research/status"); renderResearch();
  if((state.research.service?.worker_alive || state.research.reviewed_lab_pipeline) && !$("researchView").hidden && !document.hidden) state.researchTimer = setTimeout(() => refreshResearch().catch(reportError),5000);
}
async function controlResearch(action) {
  if(state.researchBusy) return;
  state.researchBusy = true; renderResearch();
  try { state.research = await request("/api/research/control",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action})}); }
  catch(error) { reportError(error); }
  finally { state.researchBusy = false; await refreshResearch().catch(reportError); }
}
function renderResearch() {
  const research = state.research;
  if(!research) return;
  const service = research.service || {}; const controls = service.controls || {};
  $("startResearch").disabled = state.researchBusy || !(controls.start || controls.resume);
  $("pauseResearch").disabled = state.researchBusy || !controls.pause;
  $("cancelResearch").disabled = state.researchBusy || !controls.cancel;
  $("startResearch").textContent = t(service.state === "paused" ? "resumeResearch" : "startResearch");
  $("researchRun").hidden = !service.run_id; $("researchRun").textContent = service.run_id ? `${t("researchRun")} · ${service.run_id}` : "";
  const stateKey = `researchState_${research.state}`; $("researchState").textContent = dictionaries[state.language][stateKey] ? t(stateKey) : t("researchPaused");
  if(service.state === "stopping") $("researchState").textContent = t("researchStopping");
  const phaseKey = `phase_${research.phase}`; $("researchPhase").textContent = dictionaries[state.language][phaseKey] ? t(phaseKey) : t("waitingExecution");
  const reason = service.connected && !service.ready ? service.readiness_reason || service.reason : service.state === "blocked" ? service.reason : research.reason;
  const reasonKey = `reason_${reason}`;
  $("researchReason").textContent = reason === "execution_paused" ? t("researchPausedDescription") : (dictionaries[state.language][reasonKey] ? t(reasonKey) : "");
  $("researchReason").hidden = !$("researchReason").textContent;
  for(const [id,key] of [["experimentCount","experiment_count"],["completedCount","completed_count"],["tokensUsed","tokens_used"]]) $(id).textContent = Number.isFinite(research[key]) ? countFormat(research[key]) : "—";
  renderReviewedPipeline(research.reviewed_lab_pipeline);
  const metricNames = ["recall","false_positive_rate","precision","f1","location_recall","location_precision","type_macro_f1","mean_iou"];
  const candidates = (research.best_metrics?.candidates || []).filter((candidate) => metricNames.some((key) => Number.isFinite(candidate.metrics?.[key])));
  $("bestMetricsSection").hidden = !candidates.length;
  $("bestMetrics").replaceChildren(...candidates.map((candidate) => {
    const item = element("div","metric-candidate"); const name = clean(candidate.plan_name) || candidate.experiment_id; item.append(element("dt","",name));
    const values = element("dd");
    for(const key of metricNames) if(Number.isFinite(candidate.metrics?.[key])) {
      const value = element("span","candidate-value"); const metrics = candidate.metrics;
      let formatted = percent(metrics[key]);
      if(key === "recall" && Number.isInteger(metrics.tp) && Number.isInteger(metrics.fn)) formatted += ` · ${countFormat(metrics.tp)}/${countFormat(metrics.tp+metrics.fn)}`;
      if(key === "false_positive_rate" && Number.isInteger(metrics.fp) && Number.isInteger(metrics.tn)) formatted += ` · ${countFormat(metrics.fp)}/${countFormat(metrics.fp+metrics.tn)}`;
      value.append(element("span","",t(key)),element("strong","",formatted)); values.append(value);
    }
    item.append(values); return item;
  }));
  const events = Array.isArray(research.events) ? research.events : [];
  if(!events.length) { $("researchEvents").replaceChildren(element("p","empty-inline",t("noExperiments"))); return; }
  const list = element("ol","history-list");
  for(const entry of events.slice(-15).reverse()) { const row = element("li"); const key = `event_${entry.code || entry.event || entry.type}`; row.append(element("strong","",dictionaries[state.language][key] ? t(key) : t("noEventDetails"))); if(clean(entry.plan_name)) row.append(element("p","",entry.plan_name)); const created = entry.at || entry.created_at || entry.timestamp; if(created) row.append(element("time","",dateFormat(created))); list.append(row); }
  $("researchEvents").replaceChildren(list);
}
function renderReviewedPipeline(pipeline) {
  const present = pipeline && typeof pipeline === "object";
  $("reviewedPipelineSection").hidden = !present;
  const tokenLabel = $("tokensUsed").previousElementSibling;
  tokenLabel.textContent = t(present ? "plannerTokens" : "tokensUsed");
  $("experimentCount").previousElementSibling.textContent = t(present ? "pipelineRegisteredCycles" : "experimentCount");
  $("completedCount").previousElementSibling.textContent = t(present ? "pipelineVerifiedCycles" : "completedCount");
  if(!present) return;
  if(pipeline.external_controller_active) {
    const recovery = !!pipeline.active_protected_job_id;
    $("researchState").textContent = t(recovery ? "pipelineRecoveryActive" : "researchState_running");
    $("researchPhase").textContent = t(recovery ? "pipelineRecoveryPhase" : "phase_training");
    $("researchReason").textContent = t("pipelineObservedReason");$("researchReason").hidden = false;
  }
  $("tokensUsed").textContent = Number.isFinite(pipeline.planner_usage?.consumed_tokens) ? countFormat(pipeline.planner_usage.consumed_tokens) : "—";
  const label = pipeline.external_controller_active ? "pipelineActive" : ({paused:"pipelinePaused",blocked:"pipelineBlocked",complete:"pipelineCompleteRecorded"}[pipeline.state] || "pipelineUnavailable");
  $("reviewedPipelineState").textContent = t(label);
  $("reviewedPipelineRun").textContent = clean(pipeline.training_run_id) ? `${t("pipelineRun")} · ${pipeline.training_run_id}` : "";
  const costs = pipeline.costs || {}; const rows = [];
  const metric = (name,value,seconds=false) => { if(!Number.isFinite(value) || value < 0) return; const row=element("div"); row.append(element("dt","",t(name)),element("dd","",seconds ? t("pipelineSeconds",{value:countFormat(Math.round(value*10)/10)}) : countFormat(value))); rows.push(row); };
  metric("pipelineWall",costs.training_attempt_known_wall_seconds_subtotal,true);
  metric("pipelineMigration",costs.migration_wall_seconds,true);
  metric("pipelineUpdates",pipeline.last_recorded_durable_updates ?? pipeline.migration?.updates);
  metric("pipelineExposures",pipeline.migration?.committed_exposures);
  if(Array.isArray(costs.unknown_training_wall_cost_records) && costs.unknown_training_wall_cost_records.length) { const row=element("div"); row.append(element("dt","",t("pipelineUnknownCost")),element("dd","",countFormat(costs.unknown_training_wall_cost_records.length))); rows.push(row); }
  $("reviewedPipelineMetrics").replaceChildren(...rows);
  $("reviewedPipelineNote").textContent = t("pipelineNote");
  if(costs.active_training_time_record_pending) $("reviewedPipelineNote").textContent += ` ${t("pipelineActiveCostPending")}`;
}
function changeTab(tab) {
  const inspection = tab === "inspection";
  $("inspectionView").hidden = !inspection; $("researchView").hidden = inspection;
  $("inspectionTab").classList.toggle("active",inspection); $("researchTab").classList.toggle("active",!inspection);
  $("inspectionTab").toggleAttribute("aria-current",inspection); $("researchTab").toggleAttribute("aria-current",!inspection);
  (inspection ? $("inspectionTab") : $("researchTab")).setAttribute("aria-current","page");
  if(inspection) { clearTimeout(state.researchTimer); requestAnimationFrame(resizeImage); } else refreshResearch().catch(reportError);
}

$("language").addEventListener("change",() => {state.language = $("language").value === "vi" ? "vi" : "ko"; remember("language",state.language); applyLanguage();});
$("inspectionTab").addEventListener("click",() => changeTab("inspection")); $("researchTab").addEventListener("click",() => changeTab("research"));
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
$("refreshResearch").addEventListener("click",() => refreshResearch().catch(reportError));
$("startResearch").addEventListener("click",() => controlResearch(state.research?.service?.state === "paused" ? "resume" : "start"));
$("pauseResearch").addEventListener("click",() => controlResearch("pause"));
$("cancelResearch").addEventListener("click",() => controlResearch("cancel"));
document.addEventListener("visibilitychange",() => {if(document.hidden) clearTimeout(state.researchTimer);else if(!$("researchView").hidden) refreshResearch().catch(reportError);});
document.addEventListener("keydown",(event) => {if(event.key === "Escape" && state.draw) {event.preventDefault();setDraw(false);}});
window.addEventListener("beforeunload",(event) => {if(state.dirty) {event.preventDefault();event.returnValue = "";}});
window.addEventListener("resize",resizeImage);
applyLanguage();
const initial = await Promise.allSettled([request("/api/config"),request("/api/inspections")]);
if(initial[0].status === "fulfilled") {state.config = initial[0].value;renderOptions();renderCurrent(false);} else reportError(initial[0].reason);
if(initial[1].status === "fulfilled") {state.items = initial[1].value.items || [];renderList();} else if(initial[0].status === "fulfilled") reportError(initial[1].reason);
