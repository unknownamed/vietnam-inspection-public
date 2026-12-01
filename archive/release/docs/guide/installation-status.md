# 설치·실행 범위 / Phạm vi cài đặt và vận hành

[첫 화면 / Trang chính](../../README.md)

## 제출 패키지 / Gói nộp

기존 모델과 기능, 설치 런처, 한국어·베트남어 안내, 원본 영상·GIF·화면 자료를 릴리즈 한 개로 제공합니다. 사용자 요청에 따라 추가 테스트와 모델 기동 반복은 하지 않습니다. 사용자가 제공한 배포 링크 [https://mnc-inspection-demo.pages.dev/](https://mnc-inspection-demo.pages.dev/)를 안내합니다. 이번 변경에서는 새 배포나 추가 실행 테스트를 하지 않습니다.

Cung cấp một bản phát hành gồm mô hình/chức năng hiện có, trình cài/chạy, hướng dẫn Hàn–Việt và video/GIF/ảnh giao diện gốc. Theo yêu cầu người dùng, không chạy thêm kiểm thử hoặc khởi động lại mô hình. Đã thêm liên kết triển khai do người dùng cung cấp: [https://mnc-inspection-demo.pages.dev/](https://mnc-inspection-demo.pages.dev/). Thay đổi này không triển khai mới hoặc kiểm thử thực thi thêm.

| 항목 / Hạng mục | 확인 범위 / Phạm vi đã xác nhận |
|---|---|
| 설치 / Cài đặt | ZIP을 새 폴더에 풀어 별도 Windows 호스트 환경과 팀원 모델 환경의 설치를 완료했습니다. 설치 단계 모델 호출은 없습니다. / Đã giải nén ZIP vào thư mục mới và cài môi trường Windows cùng môi trường mô hình của thành viên. Bước cài đặt không gọi mô hình. |
| 새 모델 기동 / Khởi động mô hình mới | 등록 서버의 I/O 압력 보호 조건으로 중단됐습니다. 이 ZIP의 전체 모델 기동·새 검사 통과는 확인되지 않았습니다. 추가 재시도하지 않습니다. / Đã dừng theo điều kiện bảo vệ áp lực I/O của máy chủ đăng ký. Chưa xác nhận toàn bộ mô hình khởi động và kiểm tra mới thành công từ ZIP này; không thử lại thêm. |
| 기존 기능 / Chức năng hiện có | 기존 릴리즈의 누적 로컬 30항목 검수와 실제 검사 기록을 재사용합니다. 새 설치 ZIP의 전 기능 통과로 바꾸지 않습니다. / Dùng lại 30 hạng mục kiểm tra cục bộ tích lũy và hồ sơ kiểm tra thực tế của bản trước; không coi đó là toàn bộ chức năng ZIP mới đã được kiểm chứng. |
| 기본 모델 / Mô hình nền | DINOv3-7B 약 25 GiB 본체는 ZIP에 포함하지 않습니다. 고정 모델명·revision·파일별 SHA를 제공하며 권한 있는 다운로드 또는 준비된 서버 캐시가 필요합니다. / Không kèm mô hình nền DINOv3-7B khoảng 25 GiB. Có tên, revision và SHA từng tệp; cần quyền tải hoặc cache máy chủ đã chuẩn bị. |
| 학습 자산 / Tài sản đã huấn luyện | Surface/Thread head, 팀원 전용 backbone·AMF/ANMF head와 판정/유형 자산을 포함합니다. / Kèm head Surface/Thread, backbone riêng của nhóm, head AMF/ANMF và tài sản phán định/phân loại. |
| 지원 환경 / Môi trường hỗ trợ | 지정 Windows PC와 등록된 연구실 서버 연결용입니다. 임의의 다른 PC·서버에서 무설정 즉시 실행된다는 보장은 없습니다. / Dành cho PC Windows chỉ định và máy chủ phòng thí nghiệm đã đăng ký; không bảo đảm chạy ngay không cấu hình trên PC/máy chủ bất kỳ. |
| 최초 설정 / Thiết lập ban đầu | Python 3.12, 지정 GPU, 패키지 밖의 서버 연결 설정·SSH 인증·Codex 로그인이 필요합니다. 비밀번호·토큰은 동봉하지 않습니다. / Cần Python 3.12, GPU chỉ định, cấu hình kết nối và xác thực SSH/đăng nhập Codex ở ngoài gói. Không kèm mật khẩu/token. |
| 촬영 자료 / Tư liệu ghi hình | 기존 실제 프론트의 저장 결과 재열람 장면입니다. 새 ZIP 전체 기동·검사 시간 측정 자료는 아닙니다. / Là thao tác mở lại kết quả đã lưu trên giao diện thực tế; không phải bằng chứng khởi động toàn bộ ZIP mới hoặc đo thời gian kiểm tra mới. |
| HTTPS | [배포·시연 페이지 / Trang triển khai và trình diễn](https://mnc-inspection-demo.pages.dev/). 사용자 제공 주소 등록; 이번 변경의 새 배포·검사 연결 테스트 없음. / Địa chỉ do người dùng cung cấp; không triển khai mới hoặc thử kết nối kiểm tra trong lần thay đổi này. |

## 문안 생성의 알려진 경계 / Giới hạn đã biết khi tạo nội dung

별도 실제 Surface 검사 뒤 Codex 문안 생성은 실행 기록의 세션 식별 검사에서 실패했습니다. UTC/로컬 날짜 경계의 수정본을 준비했지만 실제 서비스에 연결한 새 생성 통과는 확인하지 않았습니다. 원 검사와 이전 저장 보고서는 보존합니다. 추가 테스트를 하지 않는 이번 게시에서는 이 항목을 통과로 바꾸지 않습니다.

Sau một lần kiểm tra Surface thực tế riêng, tạo nội dung Codex thất bại ở kiểm tra định danh phiên trong hồ sơ thực thi. Đã chuẩn bị sửa ranh giới ngày UTC/cục bộ nhưng chưa xác nhận tạo mới thành công khi gắn vào dịch vụ. Giữ nguyên kiểm tra gốc và báo cáo đã lưu; lần công bố không kiểm thử thêm này không đổi mục đó thành đạt.

## 제출 ZIP 정리 / Dọn ZIP nộp

미사용 소스 사본 252개와 관련 목록 파일 1개를 제거하고 매니페스트 참조를 동일 내용의 보존 파일로 옮겼습니다. 기존 설치기가 사용하는 실행 소스·고정 설치 입력·가중치·원본 영상은 보존했습니다. 정리 후 추가 설치·기동·기능 테스트는 사용자 요청에 따라 하지 않았으며, 기존 실행 제한을 통과로 바꾸지 않습니다.

Đã bỏ 252 tệp sao nguồn không dùng cùng một tệp danh mục, chuyển tham chiếu manifest tới tệp cùng nội dung được giữ lại. Giữ mã thực thi, đầu vào cố định, trọng số và video gốc mà trình cài dùng. Theo yêu cầu người dùng, không thử cài/khởi động/chức năng thêm sau khi dọn; không đổi các giới hạn thực thi đã biết thành đạt.
