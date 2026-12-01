# 제출 제품의 소유 실행 경로 / Phiên chạy sản phẩm có quản lý

현재 이 소스는 **SOURCE_READY 검토 후보**입니다. 실제 서버·모델 실행과 독립 배포 검증을 완료했다는 뜻이 아닙니다. 기존 모델·데이터·이력·제품은 교체하지 않습니다.

Root가 제공한 비공개 session registration JSON과 정확한 SHA가 필요합니다. registration은 세 고정 scope(`casting-api14`, `surface-native9`, `thread-conditional`)의 원 base freeze, composition supplement, 실제 query registration, 유한 기능검사 budget, 외부 자산 준비 metadata 및 공개 실행 소스 핀을 지정합니다. JSON·가중치·사진·환경·credentials는 저장소에 포함하지 않습니다. Git clone만으로 실행할 수 없습니다.

```powershell
.venv/Scripts/python.exe -B profiles/reviewed-product-session-v7/run-owned-product-session-v1.py --session-registration <private-Root-registration.json> --sha256 <SHA256> --check
```

`--check` 또는 옵션 생략은 metadata만 확인합니다. 앱 생성·서버·query·설치·SSH를 시작하지 않습니다. Root가 소스와 현재 자산·기능 예산을 검토한 뒤 같은 명령의 `--check`를 `--launch`로 바꾸어 명시적으로 실행합니다. 사용자 조작 없이 검사 요청을 만들지 않습니다.

**현재 launch 범위는 Thread 조건부 유형뿐**입니다. Casting/Surface는 명시적 scope·metadata 확인만 준비했으며, 각 저장소와 원격 closure의 정확한 연결을 추가 검토하기 전 `--launch`를 거부합니다. 지원 범위를 넓혔다고 표시하지 않습니다.

실행 환경은 기존 Windows 프로젝트 Python·CPU2·private Job 8GiB·loopback입니다. 기존 `tools/run-submission-product-v4.py`가 실제 factory·ROI·보고서·취소 경로를 그대로 등록합니다. registration의 `data_dir`을 유지하면 같은 저장소로 재실행할 수 있습니다. 원 저장소 namespace는 Casting `runtime/casting-head512-image-api-v12`, Surface `runtime/dino7b-surface-location-api-v1`, Thread `runtime/submission-product-v1/<UUID>`입니다. 이미 사용 중인 포트나 다른 프로세스를 교체하지 않습니다.

종료는 registration이 지정한 새 `runtime/product-owned-sessions-v1/<UUID>` 폴더에 `END_UI_SESSION` 파일을 만듭니다. 중단은 같은 폴더의 `STOP` 또는 Ctrl+C입니다. 중단은 이 서버에서 생성한 정확한 query의 **로컬 STOP만** 요청합니다. 새 admission을 닫고 active0·query-controller idle·해당 원격 parent의 두 runtime/정리 audit·source-post·SSH close를 확인한 뒤에만 로컬 Job을 정리합니다. 클라이언트 연결 해제나 Abort만으로 원격 종료를 주장하지 않습니다. drain/소유/closure를 확인할 수 없으면 종료를 보류하고 `attention.json`을 남깁니다. OS 강제 종료·전원 차단은 이 정상 종료 경로가 아닙니다.

Tiếng Việt: `--check` chỉ kiểm tra metadata, không mở máy chủ hay chạy mô hình. Chỉ dùng `--launch` sau khi Root duyệt đúng nguồn, tài sản và ngân sách hữu hạn. Hiện chỉ cho phép Thread có ROI đã xác nhận; Casting/Surface chưa được xác minh cho launcher này. Giữ nguyên `data_dir` để mở lại lịch sử. Dùng `END_UI_SESSION` để kết thúc; `STOP` hoặc Ctrl+C yêu cầu dừng query riêng rồi chờ bằng chứng dọn dẹp thực tế. Không tự thử lại POST, tải tài sản, cài đặt hay thực hiện SSH.

`source-origin.json` ghi nguồn và SHA của các hàm đọc PID/SID/thời điểm tạo/Job/affinity đã được sao chép nguyên văn. Mã runtime công khai không import helper QA riêng tư. Các kiểm tra CPU chỉ là kiểm tra hợp đồng; không thay cho kiểm chứng máy chủ, trình duyệt hoặc mô hình thật.

V2: STOP 권한은 저장된 정확한 owner/session/request/token audit만 사용합니다. fingerprint만 일치하는 active claim은 권한이 아닙니다. 예상하지 못한 서버 종료는 준비 완료 후라도 실패로 남깁니다.

V3는 같은 소유·종료 로직으로 `tools/run-submission-product-v4.py`의 검토된 factory/cancel v2에 연결합니다. 과거 runtimefalse 실패를 통과로 바꾸거나 고정 모델 결과를 재사용하지 않습니다. 새 실제 기능검증은 Root가 단일 소유로 실행합니다.

V4는 parent의 원격 자원 정리와 데이터/runtime 자격을 구분합니다. 두 빈 자원 audit·source-post·SSH 종료를 확인하고 각 원 runtime flag를 별도로 기록합니다. runtimefalse를 통과로 바꾸지 않습니다. 최종 Job 정리는 여전히 active HTTP 0 및 검토된 controller idle을 요구하며, 허용된 lease-EOF 취소의 원문 증거·폐기 판정은 controller가 검증합니다. 정상 결과의 기존 engine verifier는 엄격한 자격 검사를 유지합니다.

V5는 이전 original loader claim 또는 overlay claim이 남아 있으면 앱/검사 진입 전 구체적인 오류로 거부하며, 이를 삭제하거나 격리하지 않습니다. 빈 runtime 폴더의 FileExistsError는 exact owner/PID/token/request audit·영구 query claim·원 동결 engine source·admission close/active HTTP 0가 모두 일치할 때만 원격 parent 미진입 실패로 기록합니다. 이 로컬 실패를 모델 성공이나 runtime 통과로 바꾸지 않으며, 최종 Job 정리에는 여전히 검토된 controller idle이 필요합니다.

V6는 검토된 submission launcher v3를 가리키는 포인터만 변경합니다. 소유·claim 사전검사·idle/STOP 조건은 V5와 동일하며 기능 예산은 Root가 제공한 원 등록만 읽습니다. 이 profile은 예산을 추가하지 않습니다.

V7은 launcher v4를 가리키는 상수 한 곳만 변경합니다. 기존 소유·claim 사전검사·idle·STOP 판정은 V6와 동일합니다. 유한 기능 예산은 Root의 별도 등록만 읽으며 이 profile은 권한을 늘리지 않습니다. 연결 대상 최종 핀 확인을 마쳤으며 실제 실행은 Root의 별도 등록으로만 수행합니다.
