# Từ giao diện đến kiểm tra và báo cáo

[Giới thiệu dịch vụ](overview.vi.md) · [Huấn luyện, đánh giá và hiệu năng](performance.vi.md) · [한국어](architecture.ko.md)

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

**Tài liệu này mô tả giao diện cục bộ thực tế và xử lý bên trong toàn bộ dịch vụ kiểm tra.** Cấu hình đã trình diễn hiện tại kết hợp API, môi trường trên máy người dùng, mô hình tại phòng nghiên cứu cùng cấu hình kết nối đã duyệt để thực hiện từ đăng ký ảnh đến kiểm tra, báo cáo tiếng Hàn/tiếng Việt và PDF.

**ZIP cục bộ để nộp gồm mã chạy, cài phụ thuộc cố định, tài sản đã huấn luyện và cấu hình mẫu.** Setup/Start/Stop chuẩn bị, chạy và đóng phiên sở hữu trên PC chỉ định và máy chủ đăng ký. Cần thiết lập máy chủ/GPU/mô hình nền/đăng nhập lần đầu. Đã cài trong thư mục mới nhưng khởi động mô hình mới bị dừng theo bảo vệ I/O; công bố không kiểm thử thêm. [Phạm vi cài đặt/vận hành](installation-status.md). Quản lý thông tin xác thực ở ngoài gói.

Liên kết HTTPS cố định: **sẽ bổ sung sau**. Không triển khai HTTPS mới để tạo bộ tài liệu nộp này.

## Quy trình sử dụng thực tế

```mermaid
flowchart TD
    A[Cấu hình đã trình diễn · trình khởi chạy] --> B[Chọn sản phẩm · mặt chụp]
    B --> C[Đăng ký ảnh]
    C --> D[Chọn tham chiếu · nạp ROI trước]
    D --> E[Sửa nhiều ROI bằng chuột · cảm ứng · số]
    E --> F[Lưu vùng · người vận hành xác nhận]
    F --> G[Yêu cầu kiểm tra]
    G --> H[Chạy hoặc dùng lại mô hình · phân tích gốc]
    H --> I[Liên kết vùng · loại lỗi · kết luận · bằng chứng]
    I --> J[Codex tạo nguyên nhân và biện pháp KO/VI]
    J --> K[Mã kiểm tra · lưu phiên bản báo cáo]
    K --> L[Người vận hành sửa · lưu phiên bản mới]
    K --> M[Chọn bản lưu · lịch sử · ngôn ngữ]
    L --> M
    M --> N[Tải trực tiếp PDF của phiên bản đã chọn]
    E -. Đổi ROI .-> O[Vô hiệu xác nhận và liên kết hiện tại]
    O --> F
```

ROI là vùng quan tâm trên ảnh. Lưu nhiều ROI không có nghĩa hệ thống đã suy luận độc lập lại từng vùng. Luồng AMF/ANMF liên kết phân tích toàn ảnh thực tế vào từng vùng và có thể tái sử dụng cùng phân tích gốc đã xác minh. Không sao chép điểm toàn ảnh thành kết luận độc lập cho mọi ROI. Khi ROI đổi, hệ thống kiểm tra lại hiệu lực của liên kết hiện tại và giữ kết quả, báo cáo trước trong lịch sử.

## Khi nhấn nút, harness làm gì?

Tên nút có thể khác đôi chút giữa các màn hình sản phẩm. Bảng dưới mô tả xử lý thực tế của giao diện và API. “Không gọi mô hình mới” vẫn có thể bao gồm lưu dữ liệu, xác minh và xử lý ảnh thông thường.

| Thao tác trên giao diện | Xử lý bên trong harness | Gọi mô hình mới |
|---|---|---|
| Chọn sản phẩm, mở màn hình | Chọn đường dẫn sản phẩm đã đăng ký, đọc trạng thái và kết quả có sẵn. Mở trang không tự gửi kiểm tra. | Không |
| Đăng ký ảnh | Đăng ký ảnh cùng sản phẩm, mặt chụp; tạo mục kiểm tra và trạng thái chỉnh sửa. | Không gọi mô hình kiểm tra hoặc tạo nội dung |
| Xem hướng dẫn chụp | Dùng luồng hướng dẫn xét ảnh và điều kiện đăng ký hiện tại. Tách biệt với kết quả kiểm tra. | Luồng riêng với suy luận kiểm tra |
| Nạp ROI trước | Lấy hình học từ tham chiếu theo sản phẩm, mặt chụp, phiên bản hoặc ảnh trước làm bản nháp cho ảnh hiện tại. Không tự xác nhận ảnh mới. | Không |
| Vẽ, di chuyển, đổi kích thước, nhập số ROI | Sửa bản nháp ROI trong trình duyệt và đánh dấu đã thay đổi. | Không |
| Lưu vùng | Kiểm tra tọa độ, tên, ảnh và phiên bản tham chiếu; lưu phiên bản ROI mới sau khi kiểm tra phiên bản mong đợi. | Không |
| Áp dụng cho ảnh hiện tại, xác nhận rõ ràng | Ghi người xác nhận và phiên bản ROI hiện tại. Lưu không tự thay thế xác nhận. | Không |
| Lưu tham chiếu mới | Bảo tồn hình học đã lưu thành tham chiếu hoặc phiên bản tham chiếu mới. Không ghi đè dữ liệu cũ và không tự chọn, xác nhận tham chiếu cho ảnh hiện tại. | Không |
| Kiểm tra vùng đã xác nhận | Kiểm tra ảnh, ROI, xác nhận, quyền sở hữu và phạm vi được phép; đăng ký một yêu cầu gốc. Tái sử dụng cùng phân tích đã xác minh hoặc gọi mô hình qua trình thực thi hiện có, rồi liên kết vào vùng. | Gọi mô hình kiểm tra khi cần kiểm tra mới; không gọi khi tái sử dụng kết quả hợp lệ |
| Xem trạng thái kiểm tra | Đọc tiến trình, kết thúc và liên kết kết quả của yêu cầu gốc. Hết thời gian chờ HTTP không tự được coi là thất bại hoặc đã hủy. | Không |
| Yêu cầu hủy kiểm tra | Gửi hủy theo định danh chính xác và xác minh kết thúc. Phân biệt hủy trước khi gọi mô hình với loại bỏ kết quả mới đã tạo. | Không gọi mới; tiếp tục theo dõi yêu cầu đang chạy |
| Xem kết quả, bằng chứng, phóng to | Đọc kết quả gốc, liên kết ROI, giải thích dễ hiểu, nguồn và vùng phóng to. | Không |
| Tạo nội dung | Kết hợp ROI đã xác nhận, kết quả gốc thực tế và bằng chứng phù hợp trong một tác vụ Codex có giới hạn. Mô hình kiểm tra quyết định loại lỗi, kết luận; Codex viết nguyên nhân có thể có, biện pháp và nội dung KO/VI. Mã xác minh dữ kiện, nguồn, phiên bản và định dạng rồi lưu. | Gọi Codex theo yêu cầu rõ ràng; không gọi lại mô hình kiểm tra |
| Xem trạng thái tạo | Đọc cùng lần tạo và kiểm tra lại đúng phiên bản báo cáo đã lưu. Không tự gửi yêu cầu tạo mới. | Không |
| Hủy nội dung mới | Gửi hủy cho cùng lần tạo, giữ kết quả gốc và dữ liệu người dùng đang nhập. Không tắt mô hình kiểm tra thường trú. | Không gọi mới |
| Sửa nội dung, lưu phiên bản | Kiểm tra nội dung, người sửa và phiên bản hiện tại; lưu phiên bản mới và đọc lại để xác minh. Giữ phân tích gốc. | Không |
| Đọc tiếng Hàn, tiếng Việt, lịch sử | Đọc ngôn ngữ của phiên bản đã lưu được chọn. Phân biệt lịch sử với kết quả hiện tại và giữ bản sửa chưa lưu. | Không |
| Xuất, tải PDF | Trả trực tiếp PDF ghép ảnh, ROI, kết luận và nội dung người vận hành của đúng phiên bản, ngôn ngữ đã lưu. Không tự lưu bản sửa còn dang dở. | Không |

Surface dùng lại mô hình 7B thường trú. Đường dẫn Thread đã kiểm chứng hiện chạy và dọn 7B theo từng yêu cầu có bảo vệ; không ghi là dùng lại mô hình thường trú. Số lần gọi và tiền xử lý encoder có thể khác theo đường dẫn kiểm tra. Đăng ký của trình khởi chạy đặt tối đa một truy vấn mô hình gốc cho mỗi yêu cầu đã xác nhận, cùng giới hạn encoder forward riêng cho Surface. Điều đó không có nghĩa mọi sản phẩm dùng cùng cách suy luận.

## Thành phần và trách nhiệm

```mermaid
flowchart LR
    U[Người vận hành · trình duyệt cục bộ] --> F[Giao diện KO/VI]
    F --> A[API sản phẩm trên máy người dùng]
    A --> V[Xác minh ảnh · ROI · phiên bản · quyền sở hữu]
    V --> R[Trình thực thi đã duyệt]
    R --> M[Mô hình hiện có: 7B · AMF/ANMF]
    M --> S[Phân tích gốc · liên kết vùng · lịch sử]
    S --> C[Tác nhân Codex tạo nội dung]
    E[Nguồn đã duyệt · vị trí · phạm vi áp dụng] --> C
    C --> Q[Mã xác minh đầu ra · lưu phiên bản]
    Q --> P[Giao diện · báo cáo KO/VI · PDF]
    S --> P
    P --> F
```

| Thành phần | Trách nhiệm |
|---|---|
| Mô hình kiểm tra | Suy luận kết luận, vị trí và loại lỗi được hỗ trợ từ ảnh gốc. Mô hình 7B của nhóm và động cơ AMF/ANMF giữ đường dẫn đăng ký, phạm vi xác minh riêng. |
| Mã harness | Xác minh đầu vào, quyền sở hữu và phiên bản; ngăn trùng yêu cầu; kết nối trình thực thi; ràng buộc kết quả với ROI; lưu, lịch sử, hủy và PDF. |
| Tác nhân Codex của sản phẩm | **Một tác nhân logic** xét bằng chứng và viết nguyên nhân có thể có, biện pháp, nội dung tiếng Hàn/tiếng Việt. Không tự quyết định lại hoặc ghi đè kết luận, tọa độ, loại lỗi gốc. |
| Người vận hành | Xem và xác nhận ảnh, ROI; đọc kết quả; lưu ý kiến cần thiết thành phiên bản mới có ghi người viết. |

Cấu hình mặc định cho nội dung là `gpt-6.1-sol / medium`. Trích xuất và chỉnh câu đơn giản dùng low; xung đột bằng chứng phức tạp dùng high khi có lý do và phạm vi giới hạn. Không tự chọn ultra làm mặc định. **Có tệp cấu hình không chứng minh đã gọi mô hình.** Mô hình, effort thực tế và thành công của lần gọi cần được đối chiếu với bản ghi thực thi gốc.

## Cách đọc cấu trúc thư mục

Đây là các đường dẫn chính rút gọn trong ZIP tải xuống. Nhánh mặc định trên GitHub riêng tư chứa giới thiệu, hướng dẫn và tư liệu giao diện; mã chạy và tài sản huấn luyện nằm trong ZIP tại Releases. Trình cài tạo bản chạy riêng sau khi thiết lập.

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

**Cấu hình tác nhân hỗ trợ chỉ có trong không gian phát triển**; hiện không nằm trong checkout Git này.

```text
development-workspace/
└─ .codex/agents/
   ├─ explorer.toml             # Tra cứu, tìm tệp; low; chỉ đọc
   ├─ worker.toml               # Triển khai giới hạn, kiểm tra thông thường; medium
   ├─ default.toml              # Tác vụ thông thường có giới hạn; medium
   ├─ complex-review.toml       # Rò rỉ đánh giá, bảo vệ tài nguyên, lỗi phức tạp; high
   └─ deep-analysis.toml        # Vấn đề cụ thể chưa giải được bằng high; cần lý do; ultra
```

Đây là công cụ hỗ trợ các phần việc được tác nhân chính giao trong phát triển. Mỗi nút sản phẩm không tự tạo tác nhân con hoặc chạy nhiều LLM song song. Chính sách tác nhân phát triển định nghĩa lựa chọn cấu hình và xác minh quan sát thực tế; riêng tệp này không khởi tạo tác nhân.

## Vai trò của skill

`mnc-inspection-evidence/SKILL.md` nằm trong **kho skill bên ngoài trên máy phát triển**, không phải thư mục trong repository này. Skill hướng dẫn kiểm tra nguồn gốc, vị trí trích dẫn và phạm vi áp dụng; phân biệt quan sát với dự đoán; giữ bản dịch KO/VI nhất quán; ẩn điểm thô, ID nội bộ và đường dẫn riêng khỏi giao diện người dùng. Theo hợp đồng người dùng mới nhất, có thể trình bày nguyên nhân định tính có căn cứ bằng cách diễn đạt khả năng; không khẳng định đã xác nhận nguyên nhân vật lý hoặc tự đặt xác suất số.

Skill không phải trọng số, động cơ kiểm tra hay dịch vụ độc lập. Cài skill hoặc có tệp không chứng minh sản phẩm đã tự tải, chạy skill. Người kiểm tra cũng không phải cài skill Codex cá nhân để dùng dịch vụ. Việc tích hợp sản phẩm được xác minh bằng quy tắc nội dung có phiên bản, siêu dữ liệu nguồn, kiểm tra bằng mã và bản ghi gọi thực tế.

## Bảo tồn và an toàn

Ảnh, ROI, xác nhận, kết quả gốc, bằng chứng và phiên bản báo cáo được ràng buộc với nhau. Khi lưu, hệ thống kiểm tra phiên bản mong đợi so với hiện tại. Không tạo trùng cùng yêu cầu; khi kết quả chưa rõ, đọc lại yêu cầu gốc. Đổi ROI làm thay đổi hiệu lực kết quả, nội dung hiện tại nhưng không xóa lịch sử.

Đóng trình khởi chạy hoặc rời màn hình không đồng nghĩa tắt mô hình thường trú đang được dùng lại. Nếu có tranh chấp tài nguyên thực tế, nguy cơ ảnh hưởng người khác hoặc không xác minh được quyền sở hữu, điều kiện bảo vệ bắt buộc tại phòng nghiên cứu, công việc của nhóm phải dừng an toàn trước. Không lấy tài nguyên bằng cách kết thúc tiến trình của người khác, reset GPU hoặc khởi động lại máy chủ.

## Căn cứ triển khai

Mô tả cấu trúc và nút được đối chiếu bằng mã giao diện và API kết nối. Việc trình diễn, chạy mô hình và xác minh đường dẫn triển khai mới được ghi riêng trong hồ sơ gốc. Xem tài liệu trình diễn và bản ghi nghiệm thu trong phần giới thiệu để đối chiếu hoạt động thực tế.
