# M&C · 부품 품질검사 / Kiểm tra chất lượng linh kiện

**제출용 릴리즈 전용 저장소 · Kho dành riêng cho bản phát hành để nộp**

사진과 검사 부위를 확인하고, 실제 검사 결과를 한국어·베트남어 보고서와 PDF로 남기는 로컬 서비스입니다.

Dịch vụ cục bộ để xác nhận ảnh và vùng kiểm tra, rồi lưu kết quả kiểm tra thực tế thành báo cáo và PDF bằng tiếng Hàn hoặc tiếng Việt.

## 하네스 · 모델 · 프론트 / Harness · Mô hình · Giao diện

우리 서비스는 **하네스가 모델과 프론트를 연결해 하나의 검사 흐름을 만드는 구조**입니다. 아래 세 구성의 역할을 함께 봐야 합니다.

Dịch vụ dùng **harness để kết nối mô hình và giao diện thành một quy trình kiểm tra**. Ba thành phần có các vai trò sau.

| 구성 / Thành phần | 한국어 역할 | Vai trò tiếng Việt |
|---|---|---|
| **하네스 / Harness** | 사진·ROI·확정·버전 검증, 검사 모델 실행/재사용, 부위 결과 연결, Codex 문안 요청·검증, 저장·이력·PDF, 중복 방지·취소·소유와 자원 보호를 연결 | Nối xác minh ảnh/ROI/xác nhận/phiên bản, chạy hoặc dùng lại kết quả mô hình, liên kết vùng, yêu cầu/xác minh nội dung Codex, lưu/lịch sử/PDF, chống trùng/hủy và bảo vệ sở hữu/tài nguyên |
| **모델 / Mô hình** | 우리 7B 기반 구성과 팀원 AMF/ANMF가 등록 경로별 검사 추론을 담당. 제품 Codex는 원 검사 사실을 바탕으로 원인 후보·조치·KO/VI 문안을 작성 | Cấu hình 7B của nhóm và AMF/ANMF thực hiện suy luận theo đường dẫn đăng ký. Codex soạn nguyên nhân có thể có, biện pháp và nội dung Hàn–Việt từ kết quả kiểm tra gốc |
| **프론트 / Giao diện** | 품목·사진 선택, ROI 편집/확정, 검사·문안 요청, 결과·근거·보고서 검토, 언어 전환과 PDF 다운로드 | Chọn sản phẩm/ảnh, sửa/xác nhận ROI, yêu cầu kiểm tra/nội dung, xem kết quả/căn cứ/báo cáo, đổi ngôn ngữ và tải PDF |

```text
프론트 / Giao diện
  → 하네스: 입력·ROI·요청 검증 / Harness: xác minh đầu vào, ROI, yêu cầu
  → 검사 모델 / Mô hình kiểm tra
  → 하네스: 원 결과·부위·이력 연결 / Harness: liên kết kết quả, vùng, lịch sử
  → 문안 생성 요청 시 Codex / Codex khi có yêu cầu tạo nội dung
  → 하네스: 문안 검증·차수 저장·PDF / Harness: xác minh, lưu phiên bản, PDF
  → 프론트: 결과·보고서 / Giao diện: kết quả, báo cáo
```

**[로컬 제출 릴리즈 다운로드](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** · 실행 ZIP 한 개, 한국어·베트남어 안내, 원본 영상·GIF를 제공합니다. 설치 런처와 학습 자산을 포함하며 큰 기본 모델은 고정 모델명·버전으로 준비합니다.

**[Tải bản phát hành cục bộ để nộp](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** · Một ZIP chạy, hướng dẫn Hàn–Việt và video/GIF gốc. Kèm trình cài/chạy và tài sản đã huấn luyện; chuẩn bị mô hình nền lớn theo tên/phiên bản cố định.

새 폴더 설치는 완료했습니다. 새 모델 기동은 서버 자원 보호 조건으로 중단됐으며, 사용자 요청에 따라 추가 테스트 없이 게시합니다. 최초 서버·모델·로그인 설정이 필요합니다. **[설치 범위와 알려진 제한](docs/guide/installation-status.md)**.

Đã cài vào thư mục mới. Khởi động mô hình mới bị dừng theo bảo vệ tài nguyên máy chủ; công bố không kiểm thử thêm theo yêu cầu người dùng. Cần thiết lập máy chủ, mô hình và đăng nhập lần đầu. **[Phạm vi và giới hạn đã biết](docs/guide/installation-status.md)**.

| 한국어 | Tiếng Việt |
|---|---|
| [소개·설치·사용법](docs/guide/overview.ko.md) | [Giới thiệu, cài đặt và sử dụng](docs/guide/overview.vi.md) |
| [학습·평가·실측 성능](docs/guide/performance.ko.md) | [Huấn luyện, đánh giá và kết quả đo](docs/guide/performance.vi.md) |
| [버튼 동작·하네스·에이전트·스킬 구조](docs/guide/architecture.ko.md) | [Nút, harness, tác nhân và skill](docs/guide/architecture.vi.md) |

## 하네스 내부 폴더와 역할 / Thư mục và vai trò bên trong harness

실행 코드와 학습 자산은 **[Releases의 ZIP](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)** 안에 있습니다. 아래는 동봉 ZIP의 실제 하네스 경로를 줄인 것입니다. 저장소 첫 화면에서는 안내와 화면 자료를 제공합니다.

Mã chạy và tài sản đã huấn luyện nằm trong **[ZIP tại Releases](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1)**. Dưới đây là các đường dẫn harness thực tế được rút gọn trong ZIP; trang chính của kho cung cấp hướng dẫn và tư liệu giao diện.

```text
ZIP/
├─ Setup.cmd / Start.cmd / Stop.cmd
├─ configuration/                      # 연결 설정 예시 / Cấu hình mẫu
├─ installer/current-source/
│  ├─ mnc_harness/
│  │  ├─ roi_inspection_static/        # 프론트·ROI / Giao diện và ROI
│  │  ├─ Team_named_ROI_operator_factory_v58.py
│  │  ├─ operator_roi_reuse_v2.py
│  │  ├─ product_codex_profile_api_v12.py
│  │  ├─ product_codex_report_api_v7.py
│  │  ├─ product_codex_requests_v3.py
│  │  ├─ product_codex_worker_v3.py
│  │  ├─ product_codex_transport_v3.py
│  │  └─ operator_saved_report_pdf_v2.py
│  └─ configs/
│     ├─ product/                     # 제품 설정 / Cấu hình sản phẩm
│     └─ knowledge/                   # 근거 자료 / Tài liệu căn cứ
├─ mnc_harness/
│  ├─ roi_inspection_static/
│  ├─ Team_named_ROI_operator_factory_v58.py
│  ├─ Team_photo_registration_api_v6.py
│  ├─ product_multi_roi_v1.py
│  ├─ product_multi_roi_api_v1.py
│  ├─ product_multi_roi_api_team_v1.py
│  ├─ operator_roi_reuse_v2.py
│  ├─ roi_inspection_provider.py
│  ├─ dino7b_surface_location_engine_v1.py
│  ├─ thread_context25_type_engine_v2.py
│  ├─ casting_head512_image_engine_v2.py
│  ├─ team_amf_anmf_engine_v15.py
│  ├─ team_amf_anmf_runner_v15.py
│  ├─ product_codex_requests_v3.py
│  ├─ product_codex_worker_v3.py
│  ├─ product_codex_transport_v3.py
│  ├─ product_codex_store_v5.py
│  ├─ knowledge.py
│  ├─ operator_store.py
│  ├─ editable_report_v5.py
│  ├─ operator_saved_report_pdf_v2.py
│  ├─ contracts.py
│  ├─ model_port.py
│  ├─ process_runner.py
│  ├─ Surface_resident_guard_v5.py
│  ├─ product_submission_drain_v1.py
│  ├─ team_amf_anmf_session_v3.py
│  └─ adapters/
├─ profiles/                          # 실행 진입점 / Điểm vào phiên chạy
├─ deploy/                            # 설치·소유 실행 / Cài đặt và phiên sở hữu
├─ runtime/deployment-preparation/     # 준비된 학습 자산 / Tài sản đã chuẩn bị
└─ docs/guide/architecture.ko.md / architecture.vi.md
```

**위 트리는 핵심 파일을 펼친 것입니다.** 전체 실제 파일 트리와 모듈별 역할: [한국어](docs/guide/architecture.ko.md#harness-internals) · [Tiếng Việt](docs/guide/architecture.vi.md#harness-internals).

**Cây trên đã mở các tệp cốt lõi.** Toàn bộ cây tệp thực tế và vai trò: [한국어](docs/guide/architecture.ko.md#harness-internals) · [Tiếng Việt](docs/guide/architecture.vi.md#harness-internals).

| 파일·폴더 / Tệp, thư mục | 한국어 역할 | Vai trò tiếng Việt |
|---|---|---|
| `roi_inspection_static/` | 사진 등록, ROI 편집, 언어 전환과 결과·보고서 화면 | Đăng ảnh, sửa ROI, đổi ngôn ngữ và xem kết quả/báo cáo |
| `Team_named_ROI_operator_factory_v58.py` | 품목·사진·ROI·검사·보고서 흐름을 제품 API로 연결 | Nối quy trình sản phẩm/ảnh/ROI/kiểm tra/báo cáo qua API |
| `operator_roi_reuse_v2.py` | 이전 ROI를 현재 사진의 초안으로 불러와 확인·조정 | Lấy ROI cũ làm bản nháp cho ảnh hiện tại để xác nhận/điều chỉnh |
| `product_codex_profile_api_v12.py`, `product_codex_report_api_v7.py` | 제품 문안 설정과 보고서 생성 요청을 연결 | Kết nối cấu hình nội dung và yêu cầu tạo báo cáo |
| `product_codex_requests_v3.py` | 문안 생성 요청·상태·취소와 중복 방지 관리 | Quản lý yêu cầu/trạng thái/hủy và chống yêu cầu trùng |
| `product_codex_worker_v3.py`, `product_codex_transport_v3.py` | 근거·검사 결과를 바탕으로 Codex 문안을 생성하고 실행 결과 수신 | Tạo nội dung Codex từ căn cứ/kết quả kiểm tra và nhận kết quả thực thi |
| `operator_saved_report_pdf_v2.py` | 선택한 저장 차수와 언어의 PDF 생성·내보내기 | Tạo/xuất PDF đúng phiên bản đã lưu và ngôn ngữ |
| `configs/knowledge/` | 문안 검토에 쓰는 출처와 적용 범위 | Nguồn và phạm vi áp dụng dùng để rà soát nội dung |
| `profiles/`, `deploy/` | 설치·기동·소유 확인·자원 보호·해당 세션 종료 | Cài/chạy, xác nhận sở hữu, bảo vệ tài nguyên và đóng đúng phiên |

**버튼 → 내부 처리:** 사진·ROI 조작 → 제품 API의 입력·확정 확인 → 검사 요청 시 기존 모델 실행 또는 검증 결과 재사용 → 결과·부위 연결 → 문안 생성 버튼을 누르면 제품 Codex 호출 → 검증·보고서 차수 저장 → 선택한 저장본 PDF. 단순 화면 이동·ROI 편집은 새 모델 호출을 만들지 않습니다.

**Nút → xử lý bên trong:** thao tác ảnh/ROI → API xác nhận đầu vào/ROI → khi yêu cầu kiểm tra, chạy mô hình hiện có hoặc dùng lại kết quả đã xác minh → liên kết kết quả với vùng → bấm tạo nội dung để gọi Codex → xác minh/lưu phiên bản báo cáo → xuất PDF bản đã lưu. Chuyển màn hình hoặc sửa ROI không tạo lần gọi mô hình mới.

**서브에이전트·스킬:** 제품 문안 에이전트는 논리적으로 1개입니다. 개발용 `.codex/agents/`와 외부 `mnc-inspection-evidence/SKILL.md`는 개발을 돕는 설정·지침이며, 모든 버튼에서 실행되는 제품 내부 폴더로 표시하지 않습니다. 각 역할과 실제 버튼별 처리표는 아래 문서에 있습니다.

**Tác nhân phụ và skill:** sản phẩm có một tác nhân nội dung về mặt logic. `.codex/agents/` trong môi trường phát triển và `mnc-inspection-evidence/SKILL.md` ở kho bên ngoài là cấu hình/hướng dẫn hỗ trợ phát triển; không phải các thư mục sản phẩm được chạy ở mọi nút. Vai trò và bảng xử lý từng nút nằm trong tài liệu dưới đây.

**[하네스 상세 구조·버튼별 설명 — 한국어](docs/guide/architecture.ko.md)** · **[Cấu trúc harness và xử lý từng nút — Tiếng Việt](docs/guide/architecture.vi.md)**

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
