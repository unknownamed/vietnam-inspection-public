# Từ giao diện đến kiểm tra và báo cáo

[Giới thiệu dịch vụ](overview.vi.md) · [Huấn luyện, đánh giá và hiệu năng](performance.vi.md) · [한국어](architecture.ko.md)

**Tài liệu này mô tả giao diện cục bộ thực tế và xử lý bên trong toàn bộ dịch vụ kiểm tra.** Cấu hình đã trình diễn hiện tại kết hợp API, môi trường trên máy người dùng, mô hình tại phòng nghiên cứu cùng cấu hình kết nối đã duyệt để thực hiện từ đăng ký ảnh đến kiểm tra, báo cáo tiếng Hàn/tiếng Việt và PDF.

**Gói phát hành hoàn chỉnh để nộp đang được chuẩn bị.** Mục tiêu là một bản phát hành có môi trường, trọng số mô hình, mã thực thi và hướng dẫn cấu hình để có thể sử dụng thực tế sau khi thiết lập môi trường và nạp mô hình. Trình khởi chạy hiện có xác minh đăng ký, quyền sở hữu và kết nối rồi dùng lại dịch vụ đã sẵn sàng theo cấu trúc attach-only. Không giới thiệu ZIP hiện có là gói hoàn chỉnh đó hoặc khẳng định đã xác minh chạy độc lập trên máy khác. Thông tin xác thực được giữ trên máy quản lý, không đưa vào GitHub, video hoặc tệp phát hành.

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

Đây là cấu trúc rút gọn của các thư mục chính thực sự có trong checkout GitHub riêng tư. Nó không đại diện cho bản sao dữ liệu vận hành, trọng số hoặc thông tin xác thực.

```text
repository/
├─ README.md                    # Giới thiệu hai ngôn ngữ và tài liệu nộp
├─ docs/guide/                  # Giới thiệu, quy trình, kiến trúc, hiệu năng
├─ mnc_harness/
│  ├─ roi_inspection_static/     # Giao diện, ROI, KO/VI, tải tệp
│  ├─ Team_named_ROI_operator_factory_v58.py
│  ├─ product_codex_report_api_v7.py
│  ├─ product_codex_profile_api_v12.py
│  ├─ product_codex_requests_v3.py
│  ├─ product_codex_worker_v3.py
│  ├─ product_codex_transport_v3.py
│  ├─ operator_roi_reuse_v2.py
│  ├─ operator_saved_report_pdf_v2.py
│  └─ development_agent_policy_v1.py
├─ profiles/                    # Cấu hình thực thi, sở hữu, mã trình khởi chạy
├─ configs/product/             # Hợp đồng, phạm vi, tiêu chí nghiệm thu
├─ references/                  # Tài liệu tham khảo có thể chia sẻ
├─ tools/                       # Công cụ chạy, đóng gói, xác minh
└─ tests/                       # Kiểm tra mã
```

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

Đây là công cụ hỗ trợ các phần việc được tác nhân chính giao trong phát triển. Mỗi nút sản phẩm không tự tạo tác nhân con hoặc chạy nhiều LLM song song. `development_agent_policy_v1.py` định nghĩa lựa chọn cấu hình và xác minh quan sát thực tế; riêng tệp này không khởi tạo tác nhân.

## Vai trò của skill

`mnc-inspection-evidence/SKILL.md` nằm trong **kho skill bên ngoài trên máy phát triển**, không phải thư mục trong repository này. Skill hướng dẫn kiểm tra nguồn gốc, vị trí trích dẫn và phạm vi áp dụng; phân biệt quan sát với dự đoán; giữ bản dịch KO/VI nhất quán; ẩn điểm thô, ID nội bộ và đường dẫn riêng khỏi giao diện người dùng. Theo hợp đồng người dùng mới nhất, có thể trình bày nguyên nhân định tính có căn cứ bằng cách diễn đạt khả năng; không khẳng định đã xác nhận nguyên nhân vật lý hoặc tự đặt xác suất số.

Skill không phải trọng số, động cơ kiểm tra hay dịch vụ độc lập. Cài skill hoặc có tệp không chứng minh sản phẩm đã tự tải, chạy skill. Người kiểm tra cũng không phải cài skill Codex cá nhân để dùng dịch vụ. Việc tích hợp sản phẩm được xác minh bằng quy tắc nội dung có phiên bản, siêu dữ liệu nguồn, kiểm tra bằng mã và bản ghi gọi thực tế.

## Bảo tồn và an toàn

Ảnh, ROI, xác nhận, kết quả gốc, bằng chứng và phiên bản báo cáo được ràng buộc với nhau. Khi lưu, hệ thống kiểm tra phiên bản mong đợi so với hiện tại. Không tạo trùng cùng yêu cầu; khi kết quả chưa rõ, đọc lại yêu cầu gốc. Đổi ROI làm thay đổi hiệu lực kết quả, nội dung hiện tại nhưng không xóa lịch sử.

Đóng trình khởi chạy hoặc rời màn hình không đồng nghĩa tắt mô hình thường trú đang được dùng lại. Nếu có tranh chấp tài nguyên thực tế, nguy cơ ảnh hưởng người khác hoặc không xác minh được quyền sở hữu, điều kiện bảo vệ bắt buộc tại phòng nghiên cứu, công việc của nhóm phải dừng an toàn trước. Không lấy tài nguyên bằng cách kết thúc tiến trình của người khác, reset GPU hoặc khởi động lại máy chủ.

## Căn cứ triển khai

Mô tả cấu trúc và nút được đối chiếu bằng mã giao diện và API kết nối. Việc trình diễn, chạy mô hình và xác minh đường dẫn triển khai mới được ghi riêng trong hồ sơ gốc. Xem tài liệu trình diễn và bản ghi nghiệm thu trong phần giới thiệu để đối chiếu hoạt động thực tế.

- [Trình khởi chạy phát hành](../../profiles/product_release_v24/product_release_launcher_v24.ps1)
- [Kết nối giao diện sản phẩm hiện tại](../../mnc_harness/Team_named_ROI_operator_factory_v58.py)
- [Đăng ký ảnh và tham chiếu](../../mnc_harness/roi_inspection_static/Team-photo-registration-v5.js)
- [Nhiều ROI và lịch sử báo cáo](../../mnc_harness/roi_inspection_static/team-multi-roi-v4.js)
- [Kiểm tra, trạng thái và hủy](../../mnc_harness/roi_inspection_static/Team-named-ROI-operator-v9.js)
- [API nội dung sản phẩm](../../mnc_harness/product_codex_report_api_v7.py) · [API theo sản phẩm](../../mnc_harness/product_codex_profile_api_v12.py)
- [Sửa nội dung, trạng thái, phiên bản và PDF](../../mnc_harness/roi_inspection_static/product-codex-profile-v7.js)
- [Chính sách tác nhân hỗ trợ phát triển](../../mnc_harness/development_agent_policy_v1.py)
