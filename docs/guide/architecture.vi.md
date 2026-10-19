# Dịch vụ kiểm tra được kết nối bởi harness

[한국어](architecture.ko.md) · [Trang chính](../../README.md) · [Cách sử dụng](overview.vi.md) · [Huấn luyện/số đo](performance.vi.md)

**Harness là trung tâm tích hợp của dịch vụ.** Harness nhận thao tác từ giao diện, xác minh ảnh/ROI/xác nhận, kết nối mô hình cần thiết rồi quản lý kết quả, nội dung, lịch sử, báo cáo và PDF trong cùng một lượt kiểm tra. Khả năng suy luận của mô hình và màn hình thao tác là những thành phần của quy trình này.

Sản phẩm có một harness. Sơ đồ dưới mô tả **vai trò và quan hệ trong sản phẩm**. Cách bố trí các bản sao mã trong ZIP cài đặt được giải thích riêng ở phụ lục.

<a id="control-flow"></a>

## Harness kết nối mô hình với giao diện

```mermaid
flowchart TB
    F["Giao diện · ảnh/ROI, nút thao tác, màn hình kết quả"]
    subgraph H["Harness · quản lý một quy trình kiểm tra sản phẩm"]
        A["Quản lý đầu vào · ảnh, sản phẩm, ROI, xác nhận rõ ràng"]
        B["Điều phối yêu cầu · phiên bản, chống trùng, sở hữu/tài nguyên"]
        C["Liên kết kết quả · phân tích gốc và vùng kiểm tra"]
        T["Chuẩn bị nội dung · kết quả thực tế và căn cứ phù hợp"]
        D["Quản lý báo cáo · xác minh, người dùng sửa, lưu phiên bản"]
        E["Cung cấp bản lưu · kết quả/lịch sử/ngôn ngữ/PDF"]
        A --> B
        B -->|Dùng lại phân tích gốc hợp lệ| C
        C -->|Yêu cầu tạo nội dung| T
        C -->|Phân tích gốc và nội dung người viết| D
        D --> E
    end
    M["Mô hình kiểm tra · cấu hình 7B / AMF·ANMF của nhóm"]
    L["Codex sản phẩm · nguyên nhân có thể có/biện pháp/nội dung Hàn–Việt"]
    K["Căn cứ đã rà soát · nguồn và phạm vi áp dụng"]
    F -->|Yêu cầu người dùng| A
    B -->|Khi cần kiểm tra mới| M
    M -->|Kết luận/vị trí/loại được hỗ trợ gốc| C
    K --> T
    T -->|Yêu cầu tạo nội dung rõ ràng| L
    L -->|Nội dung ứng viên| D
    E -->|Kết quả và phiên bản đã lưu được chọn| F
```

| Thành phần | Trách nhiệm | Trao đổi với harness |
|---|---|---|
| Giao diện | Chọn sản phẩm/ảnh, sửa/xác nhận ROI, bấm nút, xem kết quả/báo cáo | Gửi yêu cầu người dùng; nhận trạng thái đã lưu, kết quả và PDF |
| **Harness** | Xác minh đầu vào/phiên bản/sở hữu, điều phối yêu cầu, kết nối mô hình, liên kết vùng, xác minh nội dung, lưu lịch sử/báo cáo/PDF | Nối đầu vào → yêu cầu thực thi đã xác minh → kết quả gốc → bản lưu đã kiểm tra |
| Mô hình kiểm tra | Cấu hình 7B và AMF/ANMF thực hiện suy luận theo đường dẫn đăng ký | Nhận yêu cầu qua harness; trả kết luận, vị trí, loại được hỗ trợ và kết quả tương ứng của đường chạy |
| Codex sản phẩm | Soạn nguyên nhân có thể có, biện pháp và nội dung Hàn–Việt từ kết quả gốc và căn cứ | Nhận ngữ cảnh/căn cứ do harness chuẩn bị; trả ứng viên để mã xác minh trước khi lưu |

Các hộp biểu thị trách nhiệm, không yêu cầu người dùng vận hành nhiều harness/máy chủ riêng hoặc khẳng định chỉ có một tiến trình. Sửa ảnh/ROI, đọc kết quả, sửa báo cáo và xuất PDF không cần gọi mô hình mỗi lần.

## Những trách nhiệm được harness kết nối

| Trách nhiệm | Quan hệ và xử lý | Ý nghĩa với người dùng |
|---|---|---|
| Ảnh/ROI/chuẩn | Sản phẩm/mặt chụp/ảnh → phiên bản chuẩn → ROI nháp → lưu → xác nhận rõ ràng | Quản lý để không dùng nhầm ROI ảnh trước hoặc bản nháp chưa xác nhận |
| Yêu cầu/thực thi | Đầu vào đã xác nhận → phiên bản/sở hữu/tài nguyên/chống trùng → trình thực thi → mô hình đăng ký | Mở trang không tự gửi kiểm tra; không tự lặp yêu cầu gốc |
| Kết quả/vùng | Phân tích gốc → xác minh ảnh/phiên bản ROI/trạng thái hiện tại → hiển thị vùng/lịch sử | Giữ phạm vi kết quả gốc; không sao chép điểm toàn ảnh thành kết luận độc lập mọi ROI |
| Tạo/xác minh nội dung | Kết luận/loại/vùng thực tế + căn cứ phù hợp → Codex → kiểm tra định dạng/dữ kiện/phiên bản | Phân biệt giá trị kiểm tra gốc với dự đoán nguyên nhân/biện pháp; chỉ lưu nội dung hợp lệ |
| Báo cáo/lịch sử/PDF | Phân tích gốc + nội dung tạo + sửa của người dùng → phiên bản mới → PDF đúng phiên bản/ngôn ngữ | Giữ bản cũ và khớp bản lưu được chọn với nội dung xuất |
| Hủy/bảo vệ | Định danh yêu cầu → đóng nhận yêu cầu/gửi hủy → theo dõi kết thúc/tài nguyên thực tế | Không coi hết thời gian chờ là đã hủy; chỉ điều khiển tác vụ thuộc quyền sở hữu |

## Điều gì diễn ra khi bấm nút?

Tên nút có thể khác nhẹ giữa các màn hình. Mỗi hàng nối thao tác người dùng với trạng thái và đầu ra do harness quản lý.

| Nút/thao tác | Harness xác minh, kết nối và lưu | Gọi mô hình | Kết quả trên giao diện |
|---|---|---|---|
| Chọn sản phẩm/đăng ảnh | Chọn đường sản phẩm → gắn ảnh với sản phẩm/mặt chụp → tạo mục kiểm tra và trạng thái sửa ROI | Không gọi kiểm tra/nội dung | Ảnh đăng ký và mục kiểm tra có thể sửa |
| Nạp ROI cũ/sửa vị trí, kích thước, số | Lấy hình học chuẩn trước làm bản nháp ảnh hiện tại → người dùng điều chỉnh; mỗi ảnh cần xác nhận | Không | ROI nháp trên ảnh hiện tại và trạng thái thay đổi |
| Lưu vùng/áp dụng và xác nhận | Kiểm tra tọa độ/tên/chuẩn/phiên bản mong đợi → lưu ROI → ghi người xác nhận và phiên bản hiện tại | Không | Vùng đã lưu và trạng thái xác nhận |
| Lưu thành chuẩn mới | Giữ hình học ROI đã lưu thành chuẩn/phiên bản mới; không tự thay thế xác nhận ảnh hiện tại | Không | Chuẩn có thể nạp cho ảnh tiếp theo |
| Kiểm tra vùng đã xác nhận | Kiểm tra ảnh/ROI/xác nhận/sở hữu/phạm vi → đăng ký một yêu cầu → chạy mô hình hoặc dùng lại phân tích gốc hợp lệ → liên kết vùng/lưu | Mô hình kiểm tra khi cần mới; không gọi khi dùng lại hợp lệ | Kết quả gắn với vùng hoặc trạng thái yêu cầu gốc |
| Xem kết quả/căn cứ/phóng to | Đọc phân tích gốc, liên kết ROI, giải thích, căn cứ và ảnh phóng to đã lưu | Không | Kết luận, vùng phóng to và căn cứ |
| Tạo nguyên nhân/biện pháp | Xác minh ROI đã xác nhận/phân tích gốc/căn cứ → yêu cầu Codex → kiểm tra định dạng/dữ kiện/phiên bản → lưu phiên bản tạo | Codex sản phẩm; không gọi lại mô hình kiểm tra | Nội dung Hàn–Việt đã xác minh/lưu hoặc trạng thái/lỗi tạo |
| Sửa báo cáo/lưu phiên bản | Kiểm tra nội dung/người sửa/phiên bản mong đợi → giữ phân tích gốc, lưu phiên bản mới và đọc lại | Không | Phiên bản lưu mới và nội dung người viết |
| Đổi ngôn ngữ/xem lịch sử | Đọc ngôn ngữ của phiên bản đã lưu được chọn; phân biệt với kết quả hiện tại và bản sửa chưa lưu | Không | Nội dung Hàn/Việt của đúng phiên bản |
| Xuất PDF | Ghép ảnh/ROI/kết luận/nội dung của đúng phiên bản và ngôn ngữ đã lưu, trả tệp trực tiếp | Không | Tải PDF của bản đã lưu |
| Xem trạng thái/hủy | Đọc cùng yêu cầu hoặc gửi hủy theo định danh chính xác → xác nhận kết thúc thực tế; không tự gửi kiểm tra/tạo lại | Không gọi mới | Trạng thái đang chạy/hoàn tất/lỗi/hủy |

Hướng dẫn chụp là đường xử lý riêng cho ảnh/điều kiện chụp, được phân biệt với kết quả kiểm tra gốc. Lưu nhiều ROI không đồng nghĩa từng vùng đã được suy luận độc lập.

## Ví dụ 1 · Từ nút kiểm tra đến kết quả

```mermaid
sequenceDiagram
    actor U as Người vận hành
    participant F as Giao diện
    participant H as Harness
    participant M as Mô hình kiểm tra
    participant S as Kho lưu/lịch sử
    U->>F: Bấm kiểm tra vùng đã xác nhận
    F->>H: Gửi ảnh/ROI/xác nhận hiện tại
    H->>H: Kiểm tra phiên bản/sở hữu/phạm vi/chống trùng
    alt Cần kiểm tra mới
        H->>M: Gọi mô hình qua trình thực thi đã duyệt
        M-->>H: Phân tích gốc
    else Có thể dùng lại cùng phân tích gốc
        H->>S: Đọc kết quả gốc hợp lệ
        S-->>H: Phân tích gốc đã xác minh
    end
    H->>H: Kiểm tra lại trạng thái hiện tại và liên kết vùng
    H->>S: Lưu kết quả hợp lệ và liên kết ROI
    S-->>H: Kết quả đã lưu
    H-->>F: Kết quả hoặc trạng thái của yêu cầu gốc
    F-->>U: Hiển thị kết luận/vùng/căn cứ
```

Đây là đường xử lý thành công. Với ROI chưa xác nhận, ngoài phạm vi, phiên bản thay đổi hoặc điều kiện sở hữu/tài nguyên không đạt, yêu cầu bị chặn hoặc trả trạng thái tương ứng. Nếu ảnh/ROI/trạng thái hủy đổi trong lúc xử lý, harness kiểm tra lại trước khi nhận kết quả; không tự nâng mọi kết quả mới thành kết quả hiện tại. Phần chưa xử lý không được đổi thành bình thường.

Nếu HTTP chậm, giao diện đọc lại cùng yêu cầu gốc. Hết thời gian chờ không tự xác nhận lỗi/hủy hoặc gửi POST kiểm tra mới. Surface, Thread và AMF/ANMF giữ đường thực thi và điều kiện dùng lại riêng; không được mô tả là cùng cách nạp/suy luận.

## Ví dụ 2 · Từ nút tạo nội dung đến báo cáo đã lưu

1. **Giao diện → harness:** gửi yêu cầu tạo nội dung rõ ràng cho lượt kiểm tra hiện tại.
2. **Harness:** chuẩn bị ROI đã xác nhận, phân tích gốc thực tế, phiên bản hiện tại và căn cứ phù hợp.
3. **Harness → Codex:** yêu cầu nguyên nhân có thể có, biện pháp và nội dung Hàn–Việt từ dữ kiện kiểm tra. Giữ kết luận/tọa độ/loại gốc do mô hình kiểm tra cung cấp.
4. **Codex → harness:** trả nội dung ứng viên. Mã xác minh định dạng, dữ kiện, liên kết căn cứ và phiên bản hiện tại. Ứng viên lỗi không được ghi là lưu thành công.
5. **Harness → kho lưu/giao diện:** lưu nội dung đạt kiểm tra thành phiên bản báo cáo mới và đọc cùng bản lưu trên màn hình. Sửa của người vận hành được ghi thành phiên bản tiếp theo có tác giả.

Sản phẩm có một tác nhân nội dung về mặt logic. Tác nhân phụ/skill phát triển có vai trò riêng ở phụ lục; không mô tả mỗi nút đều tạo tác nhân phụ mới.

## Ví dụ 3 · Từ nút PDF đến tệp

**Chọn phiên bản/ngôn ngữ đã lưu → harness đọc đúng bản → ghép ảnh/ROI/kết luận gốc/nội dung người viết → tải PDF trực tiếp.** Không gọi lại mô hình kiểm tra hoặc Codex. Nội dung đang sửa nhưng chưa lưu không tự đi vào PDF của bản đã lưu.

## Phạm vi mô tả và xác nhận thực thi

Tài liệu mô tả vai trò/kết nối dựa trên mã gói và hồ sơ trước. Sơ đồ không chứng minh toàn bộ ZIP mới khởi động hoặc mọi chức năng đã đạt. Đã cài môi trường vào thư mục mới nhưng khởi động mô hình mới bị dừng theo bảo vệ I/O máy chủ. Không kiểm thử thêm; dùng lại kiểm chứng/số đo trước. Giới hạn tạo nội dung và môi trường hỗ trợ được ghi tại [phạm vi cài đặt/vận hành](installation-status.md).

**Liên kết HTTPS cố định: bổ sung sau. Không triển khai trong công việc tài liệu này.**

## Phụ lục A · Bố trí tệp trong ZIP cài đặt

Sản phẩm có một harness nhưng các bản sao mã mà đầu vào/công cụ cài đặt tham chiếu nằm ở nhiều đường dẫn. `installer/current-source/mnc_harness/` là bản sao nguồn sản phẩm được cố định lúc đóng gói; `mnc_harness/` ở gốc ZIP chứa mã mà công cụ chuẩn bị cài đặt tham chiếu theo PROJECT. Một số tệp trùng nhau. Không chạy hai đường dẫn thành hai dịch vụ sản phẩm riêng.

`Setup` dùng đầu vào gói cố định, mã chuẩn bị cài đặt và phần thay đổi cần thiết để tạo bản chạy tại `runtime/application/<mã cài đặt>/`. `Start` khởi động bản đã cài đó. Vì vậy không mô tả riêng `installer/current-source/` là dịch vụ được thực thi trực tiếp. Cây dưới đây là bố trí tệp cài đặt, không phải sơ đồ vai trò sản phẩm.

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
