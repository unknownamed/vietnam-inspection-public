# M&C 통합 검사 · 현재 호스트 연결 후보 v15

**이 ZIP은 관리자가 구성한 현재 Windows 호스트의 제품 화면을 여는 진입점입니다.** Python·환경·가중치·사진 원장·비공개 설치 등록을 포함하지 않습니다. 깨끗한 PC의 독립 설치나 공개 HTTPS 서비스 자격을 뜻하지 않습니다. v12 ZIP과 원 모델·보고서·이력을 보존합니다. 새 폴더의 실제 Setup/Start/Stop 확인 전에는 최종 배포 완료가 아닙니다.

**Gói này mở các dịch vụ trên máy Windows đã được quản trị viên cấu hình.** Không kèm Python, môi trường, trọng số, dữ liệu ảnh hay đăng ký riêng. Chưa chứng nhận chạy độc lập trên máy mới hoặc phục vụ HTTPS công khai. Giữ nguyên v12 và lịch sử; cần kiểm tra Setup/Start/Stop từ thư mục giải nén mới.

| 선택 / Lựa chọn | 모델과 실제 지원 범위 / Mô hình và phạm vi |
|---|---|
| Thread · 8891 | 원 DINOv3-7B, 확정한 의심 ROI의 두 유형 조건부 비교·각 방향 25% 문맥. 자동 위치 검출이나 복수 ROI batch가 아닙니다. / Phân loại có điều kiện trên ROI nghi ngờ đã xác nhận, không phát hiện vị trí tự động. |
| Surface named ROI · 8901 | 원 DINOv3-7B·GTweight200 head, native 1024 타일 9개의 전체사진 분석을 이름 있는 부위에 연결합니다. 정상 요청 뒤 보호된 모델은 유지하며 원 journal CAS로 현재 결과를 확정합니다. / Phân tích toàn ảnh qua 9 ô rồi ánh xạ vào vùng; giữ mô hình có bảo vệ sau yêu cầu. |
| Team named ROI · 8902 | 기존 AMF/ANMF의 검증된 현재 원 분석을 확정 부위에 연결하고 저장 보고서 R1을 자동 엽니다. 이 버튼의 실제 자격은 **현재 분석 재사용·새 추론 0회**입니다. 새 사진 버튼 추론은 공통 소유 claim이 사용 중이면 거절하며 자동 재시도하지 않습니다. / Dùng lại phân tích gốc hiện tại, mở R1; nhánh đã kiểm chứng không suy luận mới. Không tự thử lại khi quyền thực hiện đang bận. |
| Team original · 8897 | 원 DINOv2 ViT-S/14와 AMF/ANMF 원 head·raw cut을 사용하는 별도 warm 전체사진 화면입니다. 새 사진 등록·제품 선택·기준·전체영역 명시 확정은 이 원 화면에서 합니다. / Màn hình gốc để đăng ký ảnh, chọn đúng sản phẩm, tham chiếu và xác nhận toàn ảnh trước suy luận. |

Surface/Team의 부위는 전체사진 원 결과의 공간 매핑입니다. 부위별 모델 호출·점수·양품·유형·확률을 새로 만들지 않습니다. Team의 semantic 표시 영역은 instance 박스 검출 성능이 아닙니다. 현재 Team 원본에 존재하지 않는 제품 참고 기준을 자동 생성하지 않습니다.

Các vùng Surface/Team chỉ ánh xạ kết quả toàn ảnh. Không tạo suy luận, điểm, kết luận tốt/xấu hay xác suất riêng từng vùng. Semantic không phải hộp instance. Không tự tạo tham chiếu sản phẩm còn thiếu.

## Setup · Start · Stop · 다시 열기 / Mở lại

1. 새 폴더에 압축을 풉니다. `Setup.cmd`에서 관리자가 별도로 전달한 **비공개 v15 설치 등록 JSON**을 선택합니다. 등록·settings JSON을 공개 ZIP에 다시 넣지 마세요. Setup은 package manifest와 현재 서비스별 source·owner PID/start/SID/실행 파일·CPU affinity·loopback listener·기능 영수증을 읽어 확인하고 이 폴더에 settings만 만듭니다. 환경이나 모델을 설치하지 않습니다.
2. `Start.cmd`에서 제품을 고릅니다. 관리자가 실행 중인 정확한 서비스만 브라우저로 엽니다. Start는 API 요청·모델 적재·사진 업로드·검사를 자동 실행하지 않습니다.
3. Thread는 사진과 기준 ROI를 저장·명시 확정한 뒤 검사합니다. Surface는 전체사진 기준을 확정하고 이름 있는 두 부위 이상을 마우스·터치 또는 수치로 저장·확정한 뒤 검사합니다. Team은 8897에서 원 사진/기준을 준비하고 8902의 같은 사진 페이지에서 두 부위 이상을 저장·명시 확정합니다. 8902의 현재 자격은 원 분석 재사용이며, 새 모델 호출 버튼의 별도 기능 자격을 대신하지 않습니다.
4. KO/VI 언어를 선택하고 보고서의 관찰·원인 검토·조치·담당·비고를 수정한 뒤 **새 의견 차수로 저장**합니다. 인쇄/PDF는 저장 차수만 사용합니다. ROI/기준을 바꾸면 현재 매핑은 무효화되고 과거 분석·의견 차수는 유지됩니다.
5. `Stop.cmd`는 이 연결 진입점을 끝냅니다. **빌린 API·모델에 STOP/END/kill을 보내지 않습니다.** 다시 `Start.cmd`로 같은 소유 화면을 열 수 있습니다. 서버/모델 재시작은 관리자가 실제 종료 영수증 후 새 소유 등록으로 수행합니다. 닫힌 서비스를 Start가 되살리지 않습니다.

Giải nén thư mục mới → Setup chọn đăng ký v15 riêng → Start chọn sản phẩm. Không tự cài môi trường, nạp mô hình, tải ảnh hay kiểm tra. Chuẩn bị ảnh/tham chiếu và xác nhận rõ ràng trước thao tác. Lưu ý kiến thành phiên bản mới trước khi in. Thay đổi ROI làm mất hiệu lực kết quả hiện tại nhưng giữ lịch sử. Stop không gửi tín hiệu đến dịch vụ mượn; mở lại bằng Start khi chủ sở hữu vẫn còn hợp lệ. Quản trị viên chịu trách nhiệm khởi động lại dịch vụ và cấp đăng ký mới.

## Bản dựng · mô hình · dữ liệu / 코드·모델·자료

공개 코드·모델·정책·런타임·샘플 식별자는 `product_release_manifest_v15.json`에 기록합니다. 정확한 원 source/CP/환경/영수증 SHA와 설치 경로는 비공개 설치 등록에서 확인합니다. ZIP의 `service-source/`는 별도로 공개 검토한 코드 사본이며, 이 진입점은 그 사본으로 서버를 시작하지 않습니다.

- **Surface 원 head 학습**: TRAIN 양성 사진 43장·원 GT 56개에서 양성 특징 2,795행, 음성 30,464행을 사용한 고정 200 optimizer update입니다. CAL/DEV는 이 head 학습에 사용하지 않았습니다. 이는 특징 행/GT 수이며 서로 다른 사진 수로 더하지 않습니다. 이 릴리즈가 head를 다시 학습하지 않습니다.
- **Surface 저장 평가**: 기존 노출 DEV32(불량12·정상20)에서 TP3/FN9/FP0/TN20, 원 instance GT20 중 위치2·예측3 중2(IoU0.5·1:1) 기록입니다. 현재 기능 화면의 한 번 성공으로 이 수치나 독립 검증 자격을 올리지 않습니다. 같은 원 head/CAL 정책의 64 정상 사진 기준을 보존합니다.
- **Thread 저장 조건부 평가**: 원 GT ROI27(지원 두 유형 10·17)의 26/27·macro F1 0.9610은 **원 GT 영역 조건부** 기록입니다. 사진에서 위치를 찾는 전체 성능·작업자 임의 ROI 성능이 아닙니다. 지원하지 않거나 측정하지 않은 유형/확률은 표시하지 않습니다.
- **Team**: 제공받은 원 backbone/head/cut을 사용합니다. 원 모델의 학습 표본 수는 제공 자료에서 확인되지 않아 숫자를 만들지 않습니다. 기존 전체사진 기능·연속 warm 요청·취소·같은 저장소 이력·ANMF 새 사진 후 부위확정/R1 검사는 기능 자격이며 정확도 평가가 아닙니다. AMF와 ANMF에 같은 참고 기준을 임의 적용하지 않습니다.

Các số Surface là dữ liệu huấn luyện head gốc và phép đo DEV đã tiếp xúc, không phải chứng nhận nhà máy. Thread 26/27 và F1 0.9610 chỉ có điều kiện trên ROI GT gốc; không phải phát hiện đầu-cuối. Team dùng trọng số/ngưỡng được cung cấp, không tự điền số mẫu huấn luyện chưa biết. Kiểm thử chức năng không thay thế đánh giá độ chính xác.

원 목표(검출95%, 정상 오탐2% 이하, 위치 재현율/정밀도 각90%, 지원 유형 macro F1 0.90)는 그대로이며 이 패키지는 목표 통과를 주장하지 않습니다. 새 학습·CAL 탐색·양자화·모델 자동 교체가 없습니다.

## 샘플과 사용 권리 / Ảnh mẫu và quyền sử dụng

`samples/Thread-demo.png`, `samples/Surface-demo.png`는 이전 공개 검토된 SoliDAIR 원 RGB PNG를 원 바이트 그대로 재사용합니다. 두 사진은 이미 노출된 선택 예시이며 새 독립 정확도 자료가 아닙니다. `samples/LICENSE-CC-BY-SA-4.0.txt` 원문과 아래 출처/저자 표시를 유지하세요. 사진 resize/crop/reencode를 하지 않았습니다. `guide/`가 있으면 별도 승인한 **저장된 과거 화면**이며 현재 버전의 새 검사 증거가 아닙니다. Team의 비공개 3CAD·Drive·로컬 전용 MPDD fixture·회사 사진·모델·특징 bank는 포함하지 않습니다.

Hai ảnh SoliDAIR là PNG RGB gốc đã duyệt, giữ nguyên byte và giấy phép CC-BY-SA-4.0. Đây là ví dụ đã tiếp xúc, không phải bộ kiểm định độc lập mới. Giữ tác giả, nguồn và giấy phép. Ảnh guide là màn hình đã lưu; không kèm ảnh Team riêng, trọng số hoặc feature bank.

## 오류와 한계 / Lỗi và giới hạn

- `release15_run_Setup_first`: 비공개 등록으로 Setup을 먼저 실행합니다. / Chạy Setup với đăng ký riêng.
- `release15_pin_changed` / `release15_package_changed`: 원 파일을 보존하고 관리자에게 확인합니다. 자동 수정·재시도하지 않습니다.
- `release15_owner_not_current` / `release15_owner_closing_or_closed` / `release15_exact_loopback_listener`: 원 서비스 소유가 바뀌거나 닫혔습니다. 관리자 새 실제 소유 등록이 필요합니다. / Cần đăng ký chủ sở hữu hiện tại.
- `release15_Team_actual_reuse_scope_only`: 새 추론이 검증됐다고 주장하는 잘못된 등록을 거절합니다. / Từ chối đăng ký mô tả sai phạm vi dùng lại.
- 보호된 resident 세션이 공통 claim을 보유하면 다른 새 요청이 차단될 수 있습니다. GPU/RAM 부족이라고 추정하거나 claim을 삭제·타 서비스를 종료해 해결하지 않습니다. / Quyền phiên đang được giữ có thể chặn yêu cầu mới; không xóa claim hoặc dừng dịch vụ khác.
- 취소 중/종료 확인 불능은 계속 차단합니다. HTTP 중단만으로 모델 종료·재입장 자격을 주지 않습니다. / Hủy HTTP không chứng minh đã kết thúc tác vụ.
- loopback 전용이며 외부 HTTPS/Cloud 운영 권한은 부여하지 않습니다. / Chỉ loopback, không cấp quyền công khai mạng.

## Thread 설치 신원 구분 / Định danh cài đặt Thread

Thread의 설치 출력 폴더 UUID와 실행 API 세션 UUID는 원 부모에서 별도로 생성합니다. v15는 등록의 출력 폴더와 원 `start.json`·`server-ready.json`을 함께 결속합니다. 두 UUID를 같다고 가정하거나 임의 ready 파일을 고르지 않습니다. 현재 PID/start/SID·부모 체인·CPU·원 private Job 증거는 계속 검사합니다. 다른 세 제품의 `ready.json`·출력 폴더 규칙은 그대로입니다.

Thư mục cài đặt và phiên API Thread có UUID riêng theo parent gốc. v15 kiểm tra đăng ký cùng start.json/server-ready.json cố định, không nới lỏng PID, chủ sở hữu hay private Job; ba sản phẩm khác giữ quy tắc cũ.
