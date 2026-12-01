# M&C 산업사진 검사 / Kiểm tra ảnh công nghiệp M&C

사진 등록부터 검사 영역 검토·확정, 측정 결과, 작업자 보고서 수정·저장까지 연결하는 서비스입니다. 이 안내는 **릴리즈 안의 사용 설명서**입니다. 실제 사용 가능 범위는 설치된 패키지 manifest의 scope를 따릅니다.

Dịch vụ kết nối đăng ký ảnh → duyệt và xác nhận ROI → kết quả đo → chỉnh sửa, lưu và mở lại báo cáo. Phạm vi chạy thực tế theo scope trong manifest của gói đã cài.

## 실행 / Khởi chạy

Windows의 승인된 기존 원정밀도 설치와 외부 7B 모델 연결이 필요합니다. 이 ZIP은 모델·환경을 자동 설치하거나 새 컴퓨터에 기존 엔진을 이주하지 않습니다. 관리자가 설치 등록과 연결을 한 번 준비한 후 사용자는 Python이나 서버를 별도로 실행하지 않습니다.

1. ZIP을 새 폴더에 풉니다. `product_release_setup_v9.cmd`를 클릭하고 제공받은 설치 등록을 선택합니다.
2. `product_release_start_v9.cmd`를 클릭합니다. 소유 실행기의 준비 확인 후 브라우저가 열립니다. 검사는 자동 실행되지 않습니다.
3. 작업을 마치면 `product_release_stop_v9.cmd`를 클릭하고 정리 완료를 기다립니다. 다시 Start하면 같은 저장소를 엽니다. 종료 요청은 정리 성공과 다르며 미확인 상태를 강제로 해제하지 않습니다.

Cần Windows có môi trường gốc và kết nối mô hình 7B đã được chuẩn bị. Giải nén → Setup và chọn đăng ký cài đặt → Start. Sau khi dùng, nhấp Stop và chờ xác minh thu dọn; Start lại giữ nguyên dữ liệu. Không tự cài môi trường, chạy kiểm tra hay tăng quyền tính toán.

## 동봉 사진으로 시연 / Thử với ảnh đi kèm

[사진별 시연 순서와 확인할 결과](samples/README.md)를 먼저 읽습니다. 동봉 사진은 현재 지원 경로에서 실제 성공한 사례를 골라 넣은 **선정 시연 예시**이며 독립 평가셋이 아닙니다. 저장 예시·미리보기를 새 실시간 추론으로 표시하지 않습니다. 사용자 사진도 해당 scope의 형식·크기로 추가할 수 있습니다.

**사진 등록 → 영역 선택/추가·이동·크기/숫자 편집 → 저장 → 명시적 확정 → 검사 → 결과·근거 → 보고서 편집·저장 → 수정본 재열기 → 미리보기·인쇄/PDF** 순서입니다. ROI 좌표는 원본 픽셀입니다. 변경하면 현재 결과를 무효화하고 다시 확정·검사하며 이전 결과는 이력에 남습니다. Casting/Surface 모델은 원본 전체 영역만 지원하고, Thread는 확정된 의심 영역의 조건부 유형 분석입니다.

Xem [hướng dẫn từng ảnh](samples/README.md). Đây là các ví dụ thành công được chọn để trình diễn, không phải tập đánh giá độc lập. Đăng ký ảnh → chỉnh ROI bằng chuột/cảm ứng hoặc tọa độ pixel gốc → lưu và xác nhận → kiểm tra → bằng chứng → sửa/lưu/mở lại báo cáo → xem trước và in/PDF. ROI đổi cần xác nhận và kiểm tra lại; lịch sử cũ được giữ nguyên.

작업자가 쓴 관찰·원인 검토·조치·담당자·비고는 원 자동 측정과 구분해 수정 차수로 저장합니다. 보정되지 않은 점수는 확률로 표시하지 않고, 확인되지 않은 유형·원인·조치 문장을 자동으로 채우지 않습니다.

Ý kiến người vận hành được lưu riêng theo phiên bản, không thay thế phép đo gốc. Điểm số chưa hiệu chuẩn không phải xác suất; không tự điền nguyên nhân hay hành động chưa được chứng minh.

## 연결 모델과 실측 / Mô hình và kết quả đã đo

공통 영상 특징은 기존 DINOv3-7B를 고정한 원정밀도 경로로 추출합니다. 아래는 **서로 다른 제품·조건의 보존된 측정**이며 합산 정확도가 아닙니다. 패키지에 선택되지 않은 모델이 자동 실행되거나 교체되지 않습니다.

| 범위 / Phạm vi | 실제 학습·보정 / Huấn luyện, hiệu chỉnh | 측정 분모·결과 / Kết quả |
|---|---|---|
| Casting 전체 RGB512 사진 판정 | TRAIN512로 정규화·선형 head 200회 업데이트, 정상 CAL128의 고정 기준 | 노출 DEV128: 불량 64/64 검출, 정상 오탐 0/64. 보존 DEV32: 16/16, 0/16. 위치·유형 성능을 뜻하지 않음. |
| Surface 전체 RGB2448×2048의 판정·위치 | 원본 9개 native1024 타일. TRAIN43사진/GT56의 양성2795·음성30464행, GT기여도 가중 head200. 정상 CAL64의 사진 최대값 기준 | 노출 DEV32: 불량 3/12 검출·정상 오탐 0/20. 위치 2/20, 박스 정밀도 2/3(IoU0.5·1:1). 유형 성능 아님. |
| Thread 확정 의심 ROI의 두 유형 | 원 GT 영역에 각 방향 25% 문맥, 고정 특징·TRAIN20 ROI의 선형 head200 | 원 GT ROI27에서 26/27, macro F1 0.9610. 소수·노출·상호의존 ROI 조건부 수치이며 작업자 임의 ROI/자동 검출부터의 성능은 미측정. |

Casting đo trên 64 ảnh lỗi và 64 ảnh bình thường đã phơi nhiễm: phát hiện 64/64, báo sai 0/64. Surface chỉ phát hiện 3/12 ảnh lỗi, định vị 2/20 GT; chưa đạt mục tiêu công nghiệp. Thread đạt 26/27 ROI có GT, F1 0,9610 **chỉ trong điều kiện ROI đã biết**, không phải hiệu năng phát hiện tự động. Không cộng các phép đo khác điều kiện và không suy rộng thành chứng nhận nhà máy.

공장 승인·전제품 범위는 검증하지 않았습니다. 작은 성공 예시가 전체 성능을 대체하지 않으며, 새로운 학습 후보가 고정 데모 모델을 자동 교체하지 않습니다. 현재 유한 기능 확인 권한과 이후 사용자 검사 정책은 별도로 관리하고, 재시작 자체로 검사 예산을 늘리지 않습니다.

## 실제 연결 구조 / Luồng xử lý

**브라우저 사진·ROI → 검사 API·버전 원장 → 서버 소유 입력과 확정 일치 검증 → 원정밀도 고정 모델 실행 → 소유·정리 검증 → 결과·근거·편집 보고서·이력**

런처는 시작·종료·같은 저장소 재실행을 맡습니다. 검사 API는 ROI 버전과 확정을 관리하고, 소유 실행기는 타 작업 보호·취소·실행 정리를 담당합니다. 보고서는 측정 원문과 작업자 수정본을 따로 보존합니다. 사용자는 브라우저의 검사 흐름만 사용합니다.

Trình duyệt → API/nhật ký phiên bản ROI → xác minh đầu vào đã xác nhận → mô hình cố định → kiểm tra sở hữu và thu dọn → kết quả, bằng chứng, báo cáo chỉnh sửa và lịch sử. Launcher chỉ điều khiển phiên; không cần chạy công cụ phát triển. Giữ riêng bản demo ổn định và phát triển hiệu năng sau này.

## 예시 사진의 출처 / Nguồn ảnh mẫu

Surface와 Thread는 SoliDAIR 20644228의 원본 PNG를 바이트 변경 없이 이름만 바꿔 동봉합니다. 저작자: Panagiota Moraiti(Tech Hive Labs), Panagiotis Mavridis(TWI-Hellas), 2026-06-11. [원 데이터](https://zenodo.org/records/20644228), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). 라이선스 전문은 `samples/LICENSE-CC-BY-SA-4.0.txt`입니다. 원본 사진의 출처·라이선스를 보존하며, 사진을 바꿔 배포하면 변경 표시와 ShareAlike 조건을 지킵니다. 제공자의 제품 보증·후원을 의미하지 않습니다. 회사 원본 사진과 Casting 변환 사진은 동봉하지 않습니다.

Ảnh Surface và Thread là PNG gốc SoliDAIR 20644228, chỉ đổi tên tệp, không thay đổi byte. Tác giả: Panagiota Moraiti (Tech Hive Labs), Panagiotis Mavridis (TWI-Hellas), 2026-06-11. Giữ nguồn và giấy phép CC BY-SA 4.0; khi phân phối ảnh đã sửa, ghi rõ thay đổi và áp dụng ShareAlike. Không hàm ý tác giả bảo chứng sản phẩm. Không kèm ảnh gốc của công ty hoặc ảnh Casting đã chuyển đổi.

예시는 과거 노출 DEV의 성공 사례를 의도적으로 고른 시연 자료입니다. Surface는 전체 ROI 1개·9 native 타일, Thread는 지정 의심 ROI의 두 유형 분석만 지원합니다. ROI 위치와 기존 결과는 `samples/README.md`에 안내하며 새 사용자 검사 결과를 보장하지 않습니다. / Đây là ví dụ thành công đã phơi nhiễm DEV được chọn có chủ đích. Surface dùng toàn ảnh với 9 ô native; Thread chỉ phân loại ROI nghi ngờ được xác nhận. Kết quả đã lưu không bảo đảm kết quả của lần kiểm tra mới.

## 수동 검사 권한 / Quyền kiểm tra thủ công

실제 설치는 과거 기능 검증 예산과 별도로 승인된 수동 검사 정책을 고정합니다. 사용자 확정 요청당 Thread/Casting 최대 1회, Surface 최대 9회 원정밀도 특징 추출만 허용하고 자동 검사·학습·CAL 변경은 허용하지 않습니다. 기존 자원 입장·단일 소유·STOP·정리 검증을 매 검사에 적용합니다. Start/Restart는 출력 세션만 새로 만들며 모델·정책·검사 권한을 바꾸지 않습니다. 이 런처의 정책 검증은 기존 엔진의 매 요청 검증을 대체하지 않습니다.

Cài đặt cố định chính sách kiểm tra thủ công riêng với ngân sách xác nhận chức năng trước đây. Mỗi yêu cầu đã xác nhận: Thread/Casting tối đa 1 lượt, Surface tối đa 9 lượt trích xuất đặc trưng gốc. Không tự kiểm tra, huấn luyện hoặc đổi CAL. Mỗi lần kiểm tra vẫn phải qua bảo vệ tài nguyên, sở hữu duy nhất, STOP và thu dọn. Start/Restart chỉ đổi phiên đầu ra; không tăng quyền tính toán.

관리자 최초 설정은 제공된 승인 등록 JSON을 `product_release_setup_v9.cmd` 위로 드래그해도 됩니다. 경로를 전달하지 않고 클릭하면 기존 파일 선택 창이 열립니다. 두 방식은 같은 핀·설치 등록 검증을 사용합니다. / Có thể kéo tệp JSON đăng ký đã duyệt lên Setup; nhấp Setup không kèm tệp vẫn mở hộp chọn. Cả hai đều dùng cùng xác minh cài đặt.
