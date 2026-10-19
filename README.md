# M&C · 부품 품질검사 / Kiểm tra chất lượng linh kiện

**제출용 릴리즈 전용 저장소 · Kho dành riêng cho bản phát hành để nộp**

사진과 검사 부위를 확인하고, 실제 검사 결과를 한국어·베트남어 보고서와 PDF로 남기는 로컬 서비스입니다.

Dịch vụ cục bộ để xác nhận ảnh và vùng kiểm tra, rồi lưu kết quả kiểm tra thực tế thành báo cáo và PDF bằng tiếng Hàn hoặc tiếng Việt.

**[로컬 제출 릴리즈 다운로드](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** · 실행 ZIP 한 개, 한국어·베트남어 안내, 원본 영상·GIF를 제공합니다. 설치 런처와 학습 자산을 포함하며 큰 기본 모델은 고정 모델명·버전으로 준비합니다.

**[Tải bản phát hành cục bộ để nộp](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** · Một ZIP chạy, hướng dẫn Hàn–Việt và video/GIF gốc. Kèm trình cài/chạy và tài sản đã huấn luyện; chuẩn bị mô hình nền lớn theo tên/phiên bản cố định.

새 폴더 설치는 완료했습니다. 새 모델 기동은 서버 자원 보호 조건으로 중단됐으며, 사용자 요청에 따라 추가 테스트 없이 게시합니다. 최초 서버·모델·로그인 설정이 필요합니다. **[설치 범위와 알려진 제한](docs/guide/installation-status.md)**.

Đã cài vào thư mục mới. Khởi động mô hình mới bị dừng theo bảo vệ tài nguyên máy chủ; công bố không kiểm thử thêm theo yêu cầu người dùng. Cần thiết lập máy chủ, mô hình và đăng nhập lần đầu. **[Phạm vi và giới hạn đã biết](docs/guide/installation-status.md)**.

| 한국어 | Tiếng Việt |
|---|---|
| [소개·설치·사용법](docs/guide/overview.ko.md) | [Giới thiệu, cài đặt và sử dụng](docs/guide/overview.vi.md) |
| [학습·평가·실측 성능](docs/guide/performance.ko.md) | [Huấn luyện, đánh giá và kết quả đo](docs/guide/performance.vi.md) |
| [버튼 동작·하네스·에이전트·스킬 구조](docs/guide/architecture.ko.md) | [Nút, harness, tác nhân và skill](docs/guide/architecture.vi.md) |

## 실제 로컬 프론트 / Giao diện cục bộ thực tế

**[원본 실행 화면 영상 · Video giao diện hoạt động gốc](https://drive.google.com/file/d/1x1op-cG_Yp3yufwdmRT-WbPMwdksG7-2/view)**

![실제 프론트 연속 화면 / Ghi liên tục giao diện thực tế](docs/media/local-surface-flow.gif)

덧붙인 제목·설명 자막 없이 실제 브라우저 화면을 연속 녹화했습니다. 두 ROI 선택, 언어 전환과 저장 결과 확인 장면입니다. 이 녹화에서는 이미 완료한 검사 결과를 읽으며 새 추론을 반복하지 않습니다. [화면 자료의 범위](docs/guide/media-provenance.md).

Ghi liên tục màn hình trình duyệt thực tế, không thêm tiêu đề hoặc phụ đề. Hiển thị chọn hai ROI, đổi ngôn ngữ và xem kết quả đã lưu. Bản ghi này đọc kết quả kiểm tra đã hoàn tất, không chạy suy luận lại. [Phạm vi tư liệu](docs/guide/media-provenance.md).

## 사용 흐름 / Quy trình sử dụng

![사용 흐름 / Quy trình sử dụng](docs/media/local-use-flow.svg)

## 학습·실측 / Huấn luyện và kết quả đo

사전학습 DINOv3-7B를 고정하고 별도 head를 학습했습니다. 아래 수치는 노출된 개발 평가 자료의 실측이며 독립 최종시험·공장 성능이 아닙니다.

Giữ cố định DINOv3-7B đã tiền huấn luyện và huấn luyện head riêng. Các số dưới đây được đo trên dữ liệu phát triển đã sử dụng; chưa phải kiểm thử cuối cùng độc lập hoặc hiệu năng tại nhà máy.

| 구성·범위 / Cấu hình và phạm vi | 불량 검출 / Phát hiện lỗi | 정상 오탐 / Báo lỗi nhầm ảnh tốt |
|---|---:|---:|
| 우리 / Nhóm chúng tôi · 7B Casting · DEV160 | 80/80 · 100% | 0/80 · 0% |
| 우리 / Nhóm chúng tôi · 7B Surface · DEV32 | 3/12 · 25% | 0/20 · 0% |
| 팀원 / Thành viên nhóm · AMF 학습 head / head đã huấn luyện | 306/477 · 64.15% | 20/579 · 3.45% |
| 팀원 / Thành viên nhóm · ANMF 학습 head / head đã huấn luyện | 138/447 · 30.87% | 3/536 · 0.56% |

Thread 유형은 **정답 ROI 제공 조건에서** 26/27, macro F1 **0.961039**입니다. 자동 검출부터의 성능은 아닙니다. 표의 구성은 평가 자료·범위가 다르므로 동일 조건의 순위로 해석하지 않습니다. 세부 방법·분모·위치 지표·한계는 언어별 성능 안내에 정리했습니다.

Phân loại Thread đạt 26/27, macro F1 **0.961039 khi đã cung cấp ROI chuẩn**; không phải hiệu năng từ bước tự phát hiện. Dữ liệu và phạm vi của các cấu hình trong bảng khác nhau, không dùng để xếp hạng cùng điều kiện. Phương pháp, số mẫu, chỉ số định vị và giới hạn được trình bày trong hướng dẫn hiệu năng từng ngôn ngữ.

**온라인 접속: 추후 배포 링크 추가 예정. 고정 HTTPS는 지금 배포하지 않습니다.**

**Truy cập trực tuyến: sẽ bổ sung liên kết sau. Hiện không triển khai HTTPS cố định.**
