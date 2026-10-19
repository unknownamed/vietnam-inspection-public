# 화면에서 검사·보고서까지

[서비스 소개](overview.ko.md) · [학습·평가와 성능](performance.ko.md) · [Tiếng Việt](architecture.vi.md)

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

**이 문서는 전체 검사 서비스의 실제 로컬 프론트와 내부 처리 구조를 설명합니다.** 현재 실증 구성은 준비된 사용자 PC의 API·실행 환경과 연구실 모델, 검토된 연결 설정을 함께 사용해 사진 등록부터 검사, 한국어·베트남어 보고서와 PDF까지 이어집니다.

**로컬 제출 ZIP은 실행 소스·고정 의존성 설치·학습 자산·설정 예시를 포함합니다.** Setup/Start/Stop으로 지정 PC와 등록 서버의 소유 세션을 준비·시작·종료하는 구성입니다. 최초 서버·GPU·기본 모델·로그인 설정이 필요합니다. 새 폴더 설치는 완료했지만 새 모델 기동은 I/O 자원 보호로 중단됐으며 추가 테스트 없이 게시합니다. [설치·실행 범위](installation-status.md). 인증정보는 패키지 밖에서 관리합니다.

고정 HTTPS 접속 링크: **추후 추가 예정**. 이 제출 자료를 위해 새 HTTPS 배포를 진행하지 않습니다.

## 실제 사용 흐름

```mermaid
flowchart TD
    A[현재 실증 구성 · 런처] --> B[품목 · 촬영면 선택]
    B --> C[사진 등록]
    C --> D[기준 선택 · 이전 ROI 불러오기]
    D --> E[마우스 · 터치 · 수치로 여러 ROI 편집]
    E --> F[부위 저장 · 작업자 명시 확정]
    F --> G[검사 요청]
    G --> H[모델 실행·재사용 · 원 분석]
    H --> I[부위 연결 · 유형 · 판정 · 근거]
    I --> J[Codex 문안 생성 · 원인과 조치 KO/VI]
    J --> K[코드 검증 · 보고서 차수 저장]
    K --> L[작업자 수정 · 새 차수 저장]
    K --> M[저장본 · 이력 · 언어 선택]
    L --> M
    M --> N[선택 차수 PDF 직접 다운로드]
    E -. ROI 변경 .-> O[현재 확정 · 결과 연결 무효화]
    O --> F
```

ROI는 사진의 관심 부위입니다. 여러 ROI를 저장했다고 각 부위를 독립적으로 새 추론했다는 뜻은 아닙니다. 팀원 AMF/ANMF 흐름은 전체사진의 실제 원 분석을 부위에 연결하며, 검증된 같은 원 분석을 재사용할 수도 있습니다. 전체사진 점수를 여러 ROI의 독립 판정처럼 복사하지 않습니다. ROI가 달라지면 현재 연결의 유효성을 다시 확인하고 과거 결과와 보고서는 이력으로 남깁니다.

## 버튼을 누르면 내부에서 하는 일

버튼 문구는 제품 화면에 따라 조금 다릅니다. 아래는 실제 프론트와 API가 담당하는 동작입니다. “새 모델 호출 없음”도 저장·검증·이미지 처리 같은 일반 작업은 수행할 수 있습니다.

| 화면 동작 | 하네스 내부 처리 | 새 모델 호출 |
|---|---|---|
| 품목 선택·화면 진입 | 등록된 제품 경로를 선택하고 현재 상태·기존 결과를 읽습니다. 페이지 진입만으로 검사를 제출하지 않습니다. | 없음 |
| 사진 등록 | 사진과 품목·촬영면을 등록하고 검사 항목을 만듭니다. 사진에 맞는 편집 상태를 준비합니다. | 검사·문안 모델 호출 없음 |
| 촬영 안내 확인 | 현재 사진·등록 조건을 검토하는 촬영 안내 경로를 사용합니다. 검사 결과와 구분합니다. | 검사 추론과 별도 경로 |
| 이전 ROI 불러오기 | 품목·촬영면·기준 버전 또는 이전 사진에서 ROI 형상을 현재 사진의 초안으로 가져옵니다. 현재 사진에 자동 확정하지 않습니다. | 없음 |
| 부위 그리기·이동·크기·수치 편집 | 브라우저의 ROI 초안을 바꾸고 변경 상태로 표시합니다. | 없음 |
| 부위 저장 | 좌표·이름·현재 사진·기준 버전을 검사하고 새 ROI 차수를 저장합니다. 이전 버전이 예상과 같은지도 확인합니다. | 없음 |
| 현재 사진에 적용·명시 확정 | 작업자와 현재 ROI 차수를 연결해 확인 기록을 저장합니다. 저장만으로 확정하지 않습니다. | 없음 |
| 새 기준 저장 | 현재 저장된 형상을 새 기준 또는 새 기준 버전으로 보존합니다. 기존 기준·결과를 덮어쓰지 않고, 새 기준 저장 자체가 현재 사진의 선택·확정을 대신하지 않습니다. | 없음 |
| 확정 부위 검사 | 현재 사진·ROI·확정·소유·허용 범위를 확인하고 하나의 원 요청을 예약합니다. 같은 검증 원 분석을 재사용하거나 기존 실행기로 원 모델 검사를 수행한 뒤 부위와 연결합니다. | 새 검사가 필요할 때 검사 모델 호출. 검증 결과 재사용 시 없음 |
| 검사 상태 확인 | 원 요청의 진행·종료·결과 연결 상태를 읽습니다. HTTP 대기 초과를 실패·취소로 바꾸지 않습니다. | 없음 |
| 검사 취소 요청 | 해당 요청의 정확한 식별자로 취소를 요청하고 종료를 확인합니다. 모델 호출 전 중단 또는 이미 나온 새 결과의 사용 취소를 구분합니다. | 새 호출 없음. 진행 중 요청은 종료 상태까지 추적 |
| 결과·근거·확대 보기 | 저장된 원 결과와 ROI 연결, 사람이 읽는 설명·근거 및 확대 영역을 읽습니다. | 없음 |
| 문안 생성 | 현재 확정 ROI·실제 원 결과·적용 가능한 근거를 묶어 제한된 Codex 작업을 요청합니다. 유형·판정은 원 검사 모델이 담당하고 Codex는 원인 후보·조치와 KO/VI 문안을 작성합니다. 코드는 사실·출처·현재 차수와 출력 형식을 검증한 뒤 저장합니다. | 명시 요청에 Codex 호출. 검사 모델 재호출 없음 |
| 생성 상태 확인 | 같은 생성 시도의 상태를 읽고 저장된 정확한 보고서 차수를 다시 확인합니다. 자동 생성 재요청을 하지 않습니다. | 없음 |
| 새 문안 취소 | 같은 생성 시도에 취소를 요청하고 원 결과·작성 중 입력을 보존합니다. 상주 검사 모델을 내리지 않습니다. | 새 호출 없음 |
| 작업자 수정·차수 저장 | 입력한 문안을 작성자·현재 보고서 차수와 함께 검증하고 새 차수로 저장·재조회합니다. 원 분석은 유지합니다. | 없음 |
| 한국어·베트남어·과거 차수 읽기 | 선택한 저장 차수의 해당 언어 문안을 읽습니다. 과거 차수는 현재 결과와 구분하고 미저장 수정은 보존합니다. | 없음 |
| PDF 내보내기·다운로드 | 선택한 저장 차수·언어의 사진·ROI·판정·작업자 문안을 결합해 PDF를 직접 반환합니다. 저장본을 내보내며 미저장 편집을 자동 저장하지 않습니다. | 없음 |

Surface는 기존 7B 상주 모델을 재사용합니다. 현재 검증된 Thread 경로는 요청별 보호된 7B 실행·정리이며, 상주 모델 재사용이라고 표시하지 않습니다. 검사 경로별 호출 수와 인코더 전처리는 다를 수 있습니다. 런처 등록은 명시적으로 확인한 요청당 최대 원 모델 query 1회를 정하고 Surface 경로의 인코더 forward 상한을 별도로 둡니다. 이를 모든 제품이 같은 추론 방식이라는 뜻으로 읽지 않습니다.

## 서비스 구성과 역할

```mermaid
flowchart LR
    U[작업자 · 로컬 브라우저] --> F[KO/VI 프론트]
    F --> A[사용자 PC의 제품 API]
    A --> V[사진 · ROI · 차수 · 소유 검증]
    V --> R[검토된 실행기]
    R --> M[기존 우리7B · 팀원 AMF/ANMF 모델]
    M --> S[원 분석 · 부위 연결 · 이력]
    S --> C[제품 Codex 문안 에이전트]
    E[검토한 근거 · 위치 · 적용 범위] --> C
    C --> Q[코드 출력 검증 · 차수 저장]
    Q --> P[화면 · KO/VI 보고서 · PDF]
    S --> P
    P --> F
```

| 구성 | 담당하는 역할 |
|---|---|
| 검사 모델 | 원 사진의 판정·위치·지원 유형을 실제 추론합니다. 우리7B와 팀원 AMF/ANMF 엔진은 각 등록 경로와 검증 범위를 유지합니다. |
| 하네스 코드 | 입력·소유·버전 검증, 중복 요청 방지, 실행기 연결, 결과와 ROI 결속, 저장·이력·취소·PDF를 담당합니다. |
| 제품 Codex 에이전트 | **논리적으로 1개**인 문안 에이전트가 근거 적용 검토와 원인 후보·조치·한국어·베트남어 문안을 작성합니다. 검사 판정·좌표·유형을 새로 결정하거나 원 값을 덮어쓰지 않습니다. |
| 작업자 | 사진과 ROI를 검토·확정하고 결과를 읽으며 필요한 의견을 작성자 기록이 있는 새 차수로 저장합니다. |

제품 문안 기본 설정은 `gpt-6.1-sol / medium`입니다. 단순 추출·정리는 low, 복잡한 근거 충돌 검토는 사유와 한정 범위가 있을 때 high를 사용하며 ultra를 자동 기본값으로 두지 않습니다. **설정 파일의 존재는 실제 호출 증거가 아닙니다.** 실제 사용 모델·effort와 호출 성공 여부는 원 실행 기록으로 확인합니다.

## 폴더를 읽는 방법

아래는 다운로드 ZIP의 실제 주요 경로를 줄인 구조입니다. 비공개 GitHub의 기본 브랜치는 소개·설명·화면 자료를 담고, 실행 코드와 학습 자산은 Releases의 ZIP으로 제공합니다. 설치 후 실행 사본은 런처가 별도 경로에 구성합니다.

```text
ZIP/
├─ README.md / README.ko.md / README.vi.md
├─ Setup.cmd / Start.cmd / Stop.cmd
├─ docs/guide/                     # KO/VI
├─ docs/media/                     # MP4 / GIF / JPG / SVG
├─ configuration/                  # installation-settings.example.json
├─ requirements/                   # fixed dependencies
├─ installer/current-source/
│  ├─ mnc_harness/
│  │  ├─ roi_inspection_static/    # frontend / ROI / KO-VI
│  │  ├─ product_codex_worker_v3.py
│  │  └─ operator_saved_report_pdf_v2.py
│  └─ configs/                     # product / knowledge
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
├─ profiles/                       # reviewed session entry points
├─ deploy/                         # installer / parent / owned runtime
├─ runtime/deployment-preparation/ # required prepared model assets/vendor
├─ samples/                        # permitted public examples
└─ package-manifest.json
```

<a id="harness-internals"></a>

## mnc_harness 내부 구조 / Cấu trúc bên trong mnc_harness

`mnc_harness/`는 프론트 파일만 담은 폴더가 아닙니다. API, ROI·기준·이력, 모델 실행 연결, Codex 문안 처리, 보고서/PDF와 자원 보호 모듈을 함께 담습니다. 실제 소스는 대부분 같은 폴더의 Python 모듈로 배치되어 있으므로, 설명을 위해 존재하지 않는 `agents/`, `models/`, `reports/` 하위 폴더를 만들어 표시하지 않습니다.

`mnc_harness/` chứa API, ROI/chuẩn/lịch sử, kết nối thực thi mô hình, xử lý nội dung Codex, báo cáo/PDF và bảo vệ tài nguyên, cùng các tệp giao diện. Phần lớn mã Python nằm trực tiếp trong cùng thư mục; không vẽ thêm các thư mục con `agents/`, `models/`, `reports/` không tồn tại.

| 실제 파일·폴더 / Tệp, thư mục thực tế | 한국어 역할 | Vai trò tiếng Việt |
|---|---|---|
| `Team_named_ROI_operator_factory_v58.py`, `Team_photo_registration_api_v6.py` | 제품 API 구성과 사진 등록 연결 | Ghép API sản phẩm và đăng ký ảnh |
| `product_multi_roi_v1.py`, `product_multi_roi_api_v1.py`, `product_multi_roi_api_team_v1.py` | 복수 ROI 차수·확정과 원 분석의 부위 연결. 이 코드 자체가 새 추론을 하는 것은 아님 | Phiên bản/xác nhận nhiều ROI và ánh xạ phân tích gốc vào vùng; bản thân mã này không chạy suy luận mới |
| `operator_roi_reuse_v2.py`, `roi_reference_api_v1.py`, `roi_reference_review_v1.py` | 이전 ROI 재사용과 기준 검토 | Dùng lại ROI và rà soát chuẩn tham chiếu |
| `roi_inspection_provider.py`, `model_port.py`, `adapters/` | 검사 실행 경계와 모델별 연결 계약. import만으로 모델을 적재하지 않음 | Ranh giới thực thi và hợp đồng kết nối mô hình; import không tự nạp mô hình |
| `dino7b_surface_location_engine_v1.py`, `thread_context25_type_engine_v2.py`, `casting_head512_image_engine_v2.py` | 우리 Surface·Thread·Casting 검사 경로 | Đường kiểm tra Surface, Thread và Casting của nhóm |
| `team_amf_anmf_engine_v15.py`, `team_amf_anmf_runner_v15.py`, `team_amf_anmf_session_v3.py` | 팀원 AMF/ANMF 엔진 연결, 소유 실행과 세션 제어 | Kết nối engine AMF/ANMF, thực thi sở hữu và điều khiển phiên |
| `product_codex_requests_v3.py`, `product_codex_worker_v3.py`, `product_codex_transport_v3.py`, `product_codex_store_v5.py` | 문안 요청·상태·실행·전송·저장 연결. 검사 판정과 문안 생성의 역할을 구분 | Nối yêu cầu/trạng thái/thực thi/truyền/lưu nội dung; tách vai trò phán định kiểm tra và soạn nội dung |
| `knowledge.py` | 검토한 산업 자료를 적용 범위에 맞게 조회. 사진 판독·유형 결정·현장 원인 확정은 하지 않음 | Tra cứu tài liệu công nghiệp đã rà soát theo phạm vi; không đọc ảnh, quyết định loại lỗi hoặc xác nhận nguyên nhân tại xưởng |
| `operator_store.py`, `storage.py`, `editable_report_v5.py`, `operator_saved_report_pdf_v2.py` | 원 분석·사진·차수 이력, 작업자 보고서 편집과 저장본 PDF | Lịch sử phân tích/ảnh/phiên bản, sửa báo cáo người vận hành và PDF bản đã lưu |
| `contracts.py`, `catalog.py` | 공통 입력·결과 형식 검증과 사용자 용어 | Xác minh định dạng đầu vào/kết quả và thuật ngữ giao diện |
| `process_runner.py`, `Surface_resident_guard_v5.py`, `product_submission_drain_v1.py`, `windows_nvml_snapshot_v1.py` | 소유 프로세스 실행·자원 관측·신규 요청 차단/진행 요청 종료 확인 | Chạy tiến trình sở hữu, quan sát tài nguyên, đóng nhận yêu cầu/xác nhận yêu cầu đang chạy kết thúc |
| `roi_inspection_static/`, `manual_roi_static/`, `branding_static/` | 브라우저 화면·ROI 조작·표시 자산. 프론트 파일이 하네스 패키지 안에 함께 배치됨 | Giao diện, thao tác ROI và tài sản hiển thị; tệp giao diện được đặt cùng trong gói harness |

여러 버전의 파일은 호환 의존성·고정된 실행 구성을 보존하기 위해 함께 들어 있습니다. 이 목록은 **동봉 파일 목록**이며 모든 버전이 동시에 실행되거나 가장 큰 버전 번호가 항상 활성이라는 뜻은 아닙니다. 실제 선택은 설치 연결과 고정 소스 설정이 결정합니다. `installer/current-source/mnc_harness/`에도 설치용 제품 소스가 들어 있으며, 아래 전체 목록은 ZIP 루트의 `mnc_harness/` 기준입니다.

Nhiều phiên bản được giữ cho phụ thuộc tương thích và cấu hình thực thi cố định. Đây là **danh sách tệp đi kèm**, không có nghĩa mọi phiên bản đều chạy đồng thời hoặc số phiên bản cao nhất luôn hoạt động. Điểm nối cài đặt và cấu hình nguồn cố định quyết định mã được dùng. `installer/current-source/mnc_harness/` cũng chứa nguồn sản phẩm cho cài đặt; danh sách đầy đủ dưới đây là `mnc_harness/` ở gốc ZIP.

<details>
<summary>전체 실제 파일 트리 / Toàn bộ cây tệp thực tế (163 tệp / 파일)</summary>

```text
└─ mnc_harness/
   ├─ Surface_resident_guard_v4.py
   ├─ Surface_resident_guard_v5.py
   ├─ Surface_resident_protocol_v1.py
   ├─ Team_multi_roi_submission_v11.py
   ├─ Team_named_ROI_local_delegate_v12.py
   ├─ Team_named_ROI_local_delegate_v13.py
   ├─ Team_named_ROI_local_factory_v22.py
   ├─ Team_named_ROI_local_factory_v23.py
   ├─ Team_named_ROI_operator_factory_v58.py
   ├─ Team_photo_registration_api_v6.py
   ├─ __init__.py
   ├─ adapters/
   │  ├─ __init__.py
   │  ├─ casting_head512_cal128_v1.py
   │  └─ dino_normal_query_v1.py
   ├─ branding_static/
   │  ├─ SOURCE.json
   │  └─ mnc-electronics-logo.png
   ├─ casting_A512_mean_query1_verifier_v1.py
   ├─ casting_head512_cal128_profile_v1.py
   ├─ casting_head512_image_api_v12.py
   ├─ casting_head512_image_engine_v2.py
   ├─ catalog.py
   ├─ company_branding_v1.py
   ├─ company_branding_v2.py
   ├─ company_branding_v3.py
   ├─ contracts.py
   ├─ dfine_operator_contract.py
   ├─ dino7b_surface_location_api_v1.py
   ├─ dino7b_surface_location_contract_v1.py
   ├─ dino7b_surface_location_engine_v1.py
   ├─ dino_normal_product_v1.py
   ├─ dino_surface_geometry_v1.py
   ├─ dinov3_7b_casting_A512_mean_query1_guard_v1.py
   ├─ dinov3_7b_offline_backbone.py
   ├─ dinov3_7b_train_assets_v2.py
   ├─ editable_report_v5.py
   ├─ frozen_operator_assets_v2.py
   ├─ knowledge.py
   ├─ lab_gpu_quiescence_v2.py
   ├─ lab_guard.py
   ├─ manual_roi.py
   ├─ manual_roi_api.py
   ├─ manual_roi_static/
   │  ├─ index.html
   │  ├─ manual-roi.css
   │  └─ manual-roi.js
   ├─ model_port.py
   ├─ operator_api.py
   ├─ operator_concise_display_v1.py
   ├─ operator_r01_observation_v2.py
   ├─ operator_r01_r02_report_api_v2.py
   ├─ operator_r02_observation_v1.py
   ├─ operator_roi_reuse_v2.py
   ├─ operator_saved_report_pdf_v2.py
   ├─ operator_store.py
   ├─ original_saved_report_downloads_v6.py
   ├─ process_runner.py
   ├─ product_capture_advisory_api_v3.py
   ├─ product_capture_advisory_v3.py
   ├─ product_codex_profile_api_v12.py
   ├─ product_codex_profile_api_v13.py
   ├─ product_codex_report_api_v7.py
   ├─ product_codex_report_api_v8.py
   ├─ product_codex_report_v5.py
   ├─ product_codex_requests_v3.py
   ├─ product_codex_store_v5.py
   ├─ product_codex_transport_v3.py
   ├─ product_codex_transport_v4.py
   ├─ product_codex_worker_v3.py
   ├─ product_codex_worker_v4.py
   ├─ product_multi_roi_api_team_v1.py
   ├─ product_multi_roi_api_v1.py
   ├─ product_multi_roi_v1.py
   ├─ product_operator_summary_api_v9.py
   ├─ product_operator_summary_v1.py
   ├─ product_original_profile_binder_v3.py
   ├─ product_original_profile_handoff_v5.py
   ├─ product_original_profile_index_v2.py
   ├─ product_original_profile_report_v2.py
   ├─ product_profile_document_v1.py
   ├─ product_profile_read_phase_v1.py
   ├─ product_start_v1.py
   ├─ product_submission_drain_v1.py
   ├─ reports.py
   ├─ roi_alignment_proposal_v1.py
   ├─ roi_inspection_provider.py
   ├─ roi_inspection_static/
   │  ├─ Team-named-ROI-operator-v6.js
   │  ├─ Team-named-ROI-operator-v9.js
   │  ├─ Team-operator-summary-report-v5.js
   │  ├─ Team-photo-registration-v5.html
   │  ├─ Team-photo-registration-v5.js
   │  ├─ Team-product-navigation-v1.js
   │  ├─ casting-assessment-binding-v14.js
   │  ├─ casting-head-history-language-v11.js
   │  ├─ casting-head512-image-overlay-v12.js
   │  ├─ dino7b_surface_location_overlay_v1.js
   │  ├─ editable_report_v3.css
   │  ├─ editable_report_v3.js
   │  ├─ operator-r01-r02-report-v2.js
   │  ├─ operator-saved-report-pdf-v1.js
   │  ├─ original-saved-report-downloads-v4.js
   │  ├─ product-capture-advisory-binding-v1.js
   │  ├─ product-capture-advisory-v1.js
   │  ├─ product-codex-profile-v7.js
   │  ├─ product-codex-report-v4.js
   │  ├─ product-multi-roi-v1.css
   │  ├─ product-multi-roi-v1.js
   │  ├─ product-multi-roi-v2.css
   │  ├─ product-operator-roi-manual-v1.js
   │  ├─ product-operator-roi-v1.css
   │  ├─ product-operator-roi-v1.js
   │  ├─ product-operator-summary-v5.js
   │  ├─ product-start-v1.html
   │  ├─ product-start-v1.js
   │  ├─ reference-review-overlay-v1.js
   │  ├─ team-amf-anmf-ui-v1.js
   │  ├─ team-multi-roi-v1.js
   │  ├─ team-multi-roi-v4.js
   │  ├─ thread-type-v2.css
   │  └─ thread-type-v3.js
   ├─ roi_reference_api_v1.py
   ├─ roi_reference_review_v1.py
   ├─ static/
   │  └─ styles.css
   ├─ storage.py
   ├─ surface7b_patch_head_cpu_v1.py
   ├─ surface7b_residual32_cpu_v1.py
   ├─ team_amf_anmf_api_v1.py
   ├─ team_amf_anmf_api_v11.py
   ├─ team_amf_anmf_api_v12.py
   ├─ team_amf_anmf_api_v14.py
   ├─ team_amf_anmf_api_v15.py
   ├─ team_amf_anmf_api_v2.py
   ├─ team_amf_anmf_contract_v1.py
   ├─ team_amf_anmf_contract_v2.py
   ├─ team_amf_anmf_contract_v3.py
   ├─ team_amf_anmf_contract_v4.py
   ├─ team_amf_anmf_engine_v1.py
   ├─ team_amf_anmf_engine_v11.py
   ├─ team_amf_anmf_engine_v12.py
   ├─ team_amf_anmf_engine_v14.py
   ├─ team_amf_anmf_engine_v15.py
   ├─ team_amf_anmf_engine_v2.py
   ├─ team_amf_anmf_held_source_v1.py
   ├─ team_amf_anmf_report_v1.py
   ├─ team_amf_anmf_runner_v1.py
   ├─ team_amf_anmf_runner_v11.py
   ├─ team_amf_anmf_runner_v12.py
   ├─ team_amf_anmf_runner_v14.py
   ├─ team_amf_anmf_runner_v15.py
   ├─ team_amf_anmf_runner_v2.py
   ├─ team_amf_anmf_session_v1.py
   ├─ team_amf_anmf_session_v2.py
   ├─ team_amf_anmf_session_v3.py
   ├─ team_component_type_feature_v1.py
   ├─ team_detected_component_presentation_v1.py
   ├─ team_numeric_type_head_v1.py
   ├─ thread_context25_type_engine_v1.py
   ├─ thread_context25_type_engine_v2.py
   ├─ thread_context25_type_query1_guard_v1.py
   ├─ thread_context25_type_query1_guard_v3.py
   ├─ thread_context25_type_query_verifier_v1.py
   ├─ thread_context25_type_v1.py
   ├─ thread_type_api_v3.py
   ├─ thread_type_journal_v1.py
   └─ windows_nvml_snapshot_v1.py
```

</details>

**개발 작업공간에만 있는 보조 에이전트 설정**은 현재 이 Git 체크아웃에 포함되지 않습니다.

```text
development-workspace/
└─ .codex/agents/
   ├─ explorer.toml             # 조회 · 파일 탐색, low, 읽기 전용
   ├─ worker.toml               # 한정 구현 · 일반 검사, medium
   ├─ default.toml              # 한정 일반 작업, medium
   ├─ complex-review.toml       # 평가 누출 · 자원 보호 · 복잡한 오류, high
   └─ deep-analysis.toml        # high로 풀리지 않은 구체적 문제, 사유 필요, ultra
```

이들은 개발 중 메인이 맡긴 일을 돕는 도구입니다. 제품의 모든 버튼이 서브에이전트를 만들거나 여러 LLM을 병렬 실행하는 구조는 아닙니다. 개발용 에이전트 정책은 작업에 맞는 설정과 실제 관측 검증을 정의하며 정책 파일만으로 에이전트를 생성하지 않습니다. 이 설정은 제출 ZIP의 필수 실행 파일이 아닙니다.

## 스킬이 담당하는 것

`mnc-inspection-evidence/SKILL.md`는 개발 호스트의 **외부 skill store**에 있으며 이 저장소의 폴더가 아닙니다. 근거 원문·정확한 위치·제품 적용 범위 확인, 관찰과 예측의 구분, KO/VI 번역 일치, 원 점수·내부 ID·사적 경로의 사용자 화면 비노출을 안내합니다. 최신 사용자 계약에 따라 근거 있는 정성적 원인 후보는 가능성 표현으로 제시하고, 확인된 물리 원인처럼 단정하거나 수치 확률을 발명하지 않습니다.

스킬 문서는 모델 가중치·검사 엔진·독립 실행 서비스가 아닙니다. 스킬 설치나 파일 존재만으로 제품에서 자동 로드·실행되었다고 주장하지 않으며, 검수자가 개인 Codex 스킬을 설치해야 서비스를 사용하는 구성도 아닙니다. 제품 연결은 버전이 정해진 문안 규칙·출처 메타데이터·코드 검증과 실제 호출 기록으로 확인합니다.

## 보존과 안전

사진·ROI·확정·원 결과·근거·보고서 차수를 함께 묶고, 저장할 때 예상 버전과 현재 버전이 같은지 확인합니다. 같은 요청을 중복 생성하지 않으며 결과가 불명확하면 원 요청을 조회합니다. ROI 변경은 현재 결과·문안의 유효성을 바꾸지만 과거 이력을 지우지 않습니다.

런처 종료나 화면 이탈은 빌린 상주 모델의 종료 명령이 아닙니다. 연구실에서 실제 경합·타인 영향 위험 또는 소유·필수 보호 확인 불능이면 우리 작업부터 안전하게 중단합니다. 타인의 프로세스 종료·GPU reset·서버 재부팅으로 자원을 확보하지 않습니다.

## 구현 근거

이 페이지의 구조·버튼 설명은 프론트와 연결 API를 읽어 정리했습니다. 실제 시연·모델 실행과 새 배포 경로의 검증은 각각 원 기록으로 확인합니다. 제출 소개의 시연 자료와 검수 기록을 함께 봅니다.
