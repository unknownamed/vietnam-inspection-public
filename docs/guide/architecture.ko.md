# 하네스가 연결하는 검사 서비스

[Tiếng Việt](architecture.vi.md) · [첫 화면](../../README.md) · [사용법](overview.ko.md) · [학습·실측](performance.ko.md)

**우리 서비스의 통합 중심은 하네스입니다.** 프론트에서 시작한 작업을 하네스가 받아 사진·ROI·확정을 확인하고, 필요한 모델을 연결한 뒤 결과·문안·이력·보고서·PDF까지 같은 검사 건으로 관리합니다. 모델의 추론 능력과 프론트의 조작 화면은 이 흐름의 각 구성입니다.

제품 하네스는 하나입니다. 아래 그림은 **제품의 역할과 연결 관계**입니다. 설치 ZIP의 코드 사본 배치는 뒤의 부록에서 따로 설명합니다.

<a id="control-flow"></a>

## 모델·프론트를 연결하는 하네스

```mermaid
flowchart TB
    F["프론트 · 사진/ROI 입력, 버튼, 결과 화면"]
    subgraph H["하네스 · 하나의 제품 검사 흐름을 관리"]
        A["입력 관리 · 사진, 품목, ROI, 명시적 확정"]
        B["요청 제어 · 현재 버전, 중복 방지, 소유/자원 확인"]
        C["결과 연결 · 원 분석과 검사 부위 결속"]
        T["문안 요청 · 검사 사실과 적용 가능한 근거 구성"]
        D["보고서 관리 · 문안 검증, 작업자 수정, 차수 저장"]
        E["저장본 제공 · 결과/이력/언어 조회, PDF"]
        A --> B
        B -->|유효한 원 분석 재사용| C
        C -->|문안 생성 요청| T
        C -->|원 분석과 작업자 작성| D
        D --> E
    end
    M["검사 모델 · 우리 7B 기반 / 팀원 AMF·ANMF"]
    L["제품 Codex · 원인 후보/조치/한국어·베트남어 문안"]
    K["검토한 근거 · 출처와 적용 범위"]
    F -->|사용자 요청| A
    B -->|새 검사가 필요할 때| M
    M -->|원 판정·위치·지원 유형| C
    K --> T
    T -->|명시적 문안 요청| L
    L -->|생성 후보| D
    E -->|결과와 선택한 저장 차수| F
```

| 구성 | 맡는 역할 | 하네스와 주고받는 것 |
|---|---|---|
| 프론트 | 품목·사진 선택, ROI 편집/확정, 버튼 조작, 결과·보고서 검토 | 하네스로 사용자 요청을 보내고 저장 상태·결과·PDF를 받음 |
| **하네스** | 입력·버전·소유 검증, 요청 제어, 모델 연결, 결과·부위 결속, 문안 검증, 이력·보고서·PDF | 사용자 입력 → 검증된 실행 요청 → 원 결과 → 검증된 저장본으로 연결 |
| 검사 모델 | 우리 7B 기반 구성과 팀원 AMF/ANMF의 등록 경로별 검사 추론 | 하네스가 실행을 요청하고 원 판정·위치·지원 유형 등 해당 경로의 결과를 받음 |
| 제품 Codex | 원 검사 사실과 근거를 바탕으로 원인 후보·조치·KO/VI 문안 작성 | 하네스가 근거와 현재 검사 상태를 전달하고, 생성 후보를 코드로 검증한 뒤 저장 |

그림의 상자는 역할 구분입니다. 여러 서버·하네스를 따로 조작하라는 뜻이나 프로세스가 반드시 하나라는 뜻은 아닙니다. 사진/ROI 편집, 결과 읽기, 보고서 편집과 PDF에 모델을 매번 호출하지 않습니다.

## 하네스가 연결하고 관리하는 일

| 책임 | 연결 관계와 처리 | 사용자에게 중요한 이유 |
|---|---|---|
| 사진·ROI·기준 관리 | 품목·촬영면·사진 → 기준 버전 → ROI 초안 → 저장 → 작업자의 명시적 확정 | 이전 사진의 ROI나 미확정 초안을 현재 검사에 잘못 사용하지 않도록 관리 |
| 요청·실행 관리 | 확정 입력 → 현재 버전·소유·자원·중복 확인 → 실행기 → 등록 모델 | 단순 화면 이동으로 검사를 제출하지 않고 같은 요청을 자동 반복하지 않음 |
| 결과와 부위 연결 | 모델 원 분석 → 원 사진·ROI 차수·현재 상태 확인 → 부위 표시·이력 | 전체사진 점수를 여러 ROI의 독립 판정으로 복사하지 않고 원 결과의 범위를 보존 |
| 문안 생성·검증 | 실제 판정·지원 유형·부위 + 적용 가능한 근거 → Codex → 형식·사실·차수 확인 | 원 검사값과 생성한 원인 후보·조치를 구분하고 검증된 생성본만 저장 |
| 보고서·이력·PDF | 원 분석 + 생성 문안 + 작업자 수정 → 새 보고서 차수 → 선택 차수·언어 PDF | 과거 결과를 덮어쓰지 않고 화면에서 고른 저장본과 내보내기 대상을 맞춤 |
| 취소·보호 | 원 요청 식별 → 신규 접수 차단/취소 요청 → 실제 종료·자원 상태 추적 | 조회 대기 초과를 취소로 오인하지 않고 소유 범위의 작업만 제어 |

## 버튼을 누르면 무엇이 이어지는가

버튼 이름은 화면에 따라 조금 다를 수 있습니다. 각 행은 사용자 조작이 하네스 안에서 어떤 상태와 결과로 이어지는지 설명합니다.

| 버튼·조작 | 하네스의 확인·연결·저장 | 모델 호출 | 화면에 돌아오는 것 |
|---|---|---|---|
| 품목 선택·사진 등록 | 등록 제품 경로 선택 → 품목·촬영면과 사진 결속 → 검사 항목과 ROI 편집 상태 준비 | 검사·문안 호출 없음 | 등록 사진, 편집 가능한 검사 항목 |
| 이전 ROI 불러오기·위치/크기/수치 편집 | 이전 기준의 형상을 현재 사진의 초안으로 읽음 → 사용자가 수정. 사진마다 확인이 필요 | 없음 | 현재 사진 위의 ROI 초안과 변경 상태 |
| 부위 저장·현재 사진에 적용/확정 | 좌표·이름·기준·예상 차수 확인 → ROI 저장 → 작업자와 현재 차수의 명시적 확정 기록 | 없음 | 저장된 부위와 확정 상태 |
| 새 기준으로 저장 | 현재 저장된 ROI 형상을 새 기준/버전으로 보존. 현재 사진의 확정을 자동 대신하지 않음 | 없음 | 다음 사진에서 불러올 수 있는 기준 |
| 확정 부위 검사 | 현재 사진·ROI·확정·소유·지원 범위 확인 → 한 요청 등록 → 새 모델 실행 또는 유효한 원 분석 재사용 → 부위 결속·저장 | 새 검사가 필요할 때 검사 모델. 유효 결과 재사용 시 없음 | 부위에 연결된 결과 또는 원 요청의 진행 상태 |
| 결과·근거·확대 보기 | 저장된 원 분석·ROI 연결·설명·근거·확대 영역을 읽음 | 없음 | 판정·부위 확대·근거 |
| 원인·조치 문안 생성 | 현재 확정·원 분석·적용 가능한 근거 확인 → Codex 요청 → 출력 형식·사실·현재 차수 검증 → 생성 차수 저장 | 제품 Codex. 검사 모델 재호출 없음 | 검증·저장된 KO/VI 문안 또는 생성 상태/오류 |
| 보고서 편집·차수 저장 | 작업자 입력·작성자·예상 차수 확인 → 원 분석을 유지한 새 차수 저장·재조회 | 없음 | 새 저장 차수와 작성 내용 |
| 언어 전환·과거 이력 | 선택한 저장 차수와 해당 언어를 읽고 현재 결과/미저장 편집과 구분 | 없음 | 선택 차수의 한국어/베트남어 내용 |
| PDF 내보내기 | 선택한 저장 차수·언어의 사진·ROI·판정·문안을 결합해 직접 반환 | 없음 | 저장본의 PDF 다운로드 |
| 상태 확인·취소 | 같은 원 요청 조회 또는 정확한 요청에 취소 전달 → 실제 종료 상태 확인. 별도 검사/생성을 자동 제출하지 않음 | 새 호출 없음 | 진행·완료·실패·취소 상태 |

촬영 안내는 사진·촬영 조건을 검토하는 별도 경로이며, 원 검사 결과와 구분합니다. ROI를 여러 개 저장했다는 사실만으로 각 부위를 독립 추론한 것으로 표시하지 않습니다.

## 예시 1 · 검사 버튼에서 결과까지

```mermaid
sequenceDiagram
    actor U as 작업자
    participant F as 프론트
    participant H as 하네스
    participant M as 검사 모델
    participant S as 저장·이력
    U->>F: 확정 부위 검사 버튼
    F->>H: 현재 사진·ROI·확정 정보로 요청
    H->>H: 현재 버전·소유·허용 범위·중복 확인
    alt 새 검사가 필요한 경우
        H->>M: 검토된 실행기로 원 모델 호출
        M-->>H: 원 분석 결과
    else 같은 원 분석을 재사용할 수 있는 경우
        H->>S: 유효한 원 결과 읽기
        S-->>H: 검증된 원 분석
    end
    H->>H: 반환 시 현재 상태와 부위 연결 재확인
    H->>S: 유효한 결과·ROI 연결 저장
    S-->>H: 저장 결과
    H-->>F: 결과 또는 원 요청의 진행 상태
    F-->>U: 판정·부위·근거 표시
```

위 흐름은 성공 경로입니다. 미확정 ROI·지원 범위 밖·변경된 차수·소유/자원 조건 미충족이면 해당 요청을 막거나 상태를 반환합니다. 모델 처리 중 사진/ROI/취소 상태가 바뀌면 반환 시 유효성을 다시 확인하며 새 결과를 현재 결과로 무조건 승격하지 않습니다. 미처리 영역을 정상으로 바꾸지 않습니다.

HTTP 응답이 늦어도 프론트는 같은 원 요청을 조회합니다. 대기 초과만으로 실패·취소를 확정하거나 검사 POST를 다시 보내지 않습니다. Surface·Thread·AMF/ANMF는 등록 실행 경로와 재사용 조건이 서로 다르며 동일한 모델 적재/추론 방식이라고 표시하지 않습니다.

## 예시 2 · 문안 생성 버튼에서 저장 보고서까지

1. **프론트 → 하네스:** 현재 검사 건의 문안 생성을 명시적으로 요청합니다.
2. **하네스:** 확정 ROI·실제 원 분석·현재 차수와 적용 가능한 근거를 함께 준비합니다.
3. **하네스 → Codex:** 검사 사실을 바탕으로 가능한 원인·조치와 한국어·베트남어 문안을 요청합니다. 원 판정·좌표·유형은 검사 모델의 값으로 유지합니다.
4. **Codex → 하네스:** 생성 후보를 돌려줍니다. 하네스 코드가 형식·사실·근거 연결·현재 차수를 검사합니다. 실패한 후보를 저장 완료로 표시하지 않습니다.
5. **하네스 → 저장/프론트:** 통과한 내용을 새 보고서 차수로 저장하고 같은 저장본을 화면에서 읽습니다. 작업자 수정은 작성자를 구분한 다음 차수로 남깁니다.

제품 문안 에이전트는 논리적으로 하나입니다. 개발용 보조 에이전트·스킬은 아래 부록의 개발 역할과 구분하며, 버튼마다 서브에이전트를 새로 생성한다고 설명하지 않습니다.

## 예시 3 · PDF 버튼에서 파일까지

**저장 차수·언어 선택 → 하네스가 그 저장본을 읽음 → 사진·ROI·원 판정·작업자 내용 결합 → PDF 직접 다운로드.** 검사 모델과 Codex를 다시 호출하지 않습니다. 화면에서 편집 중인 미저장 내용은 저장본 PDF에 자동 반영되지 않습니다.

## 구조 설명과 실행 확인 범위

이 문서는 패키지 코드와 기존 기록에 근거한 역할·연결 설명입니다. 구조 그림을 새 ZIP의 전체 기동·모든 기능 통과 증거로 사용하지 않습니다. 새 폴더 환경 설치는 완료했으나 새 모델 기동은 서버 I/O 보호로 중단됐습니다. 추가 테스트 없이 기존 검수·실측을 재사용하며, 문안 생성의 알려진 한계와 지원 환경은 [설치·실행 범위](installation-status.md)에 명시했습니다.

**고정 HTTPS 링크: 추후 추가 예정. 이번 문서 작업에서는 배포하지 않습니다.**

## 부록 A · 설치 ZIP의 파일 배치

제품 하네스는 하나지만 설치 입력·도구가 참조하는 코드 사본은 여러 경로에 있습니다. `installer/current-source/mnc_harness/`는 패키징할 때 고정한 제품 소스 사본이고, ZIP 루트 `mnc_harness/`에는 설치 준비 도구가 PROJECT 기준으로 참조하는 코드가 들어 있습니다. 일부 파일이 중복됩니다. 두 경로를 별도 제품 서비스로 실행하지 않습니다.

`Setup`은 고정된 패키지 입력·설치 준비 코드·필요한 변경분을 사용해 `runtime/application/<설치 식별자>/`에 실행본을 구성합니다. `Start`는 이 설치된 실행본을 기동합니다. 따라서 `installer/current-source/` 폴더 자체를 곧바로 실행되는 서비스라고 설명하지 않습니다. 아래 트리는 제품 역할도가 아니라 설치 파일 배치도입니다.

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
