# M&C · DEMO009 độc lập và hệ thống cục bộ008 hiện có

[Chọn ngôn ngữ](README.md) · **Staging tiếp theo v3, chưa xác nhận thực thi/đóng gói cuối**

## Mặc định: DEMO009 độc lập

Chạy `Start.cmd` để kiểm tra hash14 tệp DEMO trong gói và phụ thuộc tương đối, rồi mở `demo/demo.html` qua file:// trong trình duyệt mặc định. Không cần máy chủ, cổng, tài khoản, mô hình hay kết nối8912. Dùng trình duyệt hỗ trợ Canvas/PDF như Chrome hoặc Edge.

Chỉ kiểm tra tệp bằng `powershell.exe -NoProfile -File .\Start.ps1 -CheckOnly`. Đây không phải xác nhận thao tác UI, kiểm tra, tạo/mở PDF thật. Sai tệp thì báo lỗi, không tự mở máy chủ/mô hình.

Minh họa KO/VI/EN: ảnh → ví dụ đề xuất/duyệt ROI → chỉnh chuột/số/từng pixel → xác nhận rõ ràng → kết quả ví dụ → sửa/lưu phiên bản báo cáo → xuất/mở lại PDF. Loại lỗi/nguyên nhân/biện pháp là ví dụ chuẩn bị, không phải suy luận mô hình mới hoặc kết luận thật. Kết quả/PDF có nhãn DEMO. PDF raster có thể hạn chế chọn/tìm chữ.

## Kết nối thật riêng: giữ008 hiện có

`Start-Live.cmd` chỉ mở khi màn hình008 và năm tài sản công khai ở `8912/product-start` khớp pin candidate1 trước đó. Chỉ đọc bằng `powershell.exe -NoProfile -File .\Start-Live.ps1 -CheckOnly`. Chỉ nối máy đã cấu hình, không cài mới hoặc chạy máy chủ/mô hình mới. Không kích hoạt DEMO009 trên8912.

Đường dẫn thật giữ nguyên: chung `8912 → 8908`, Surface `8913 → 8901`, Thread `8914 → 8801`, AMF/ANMF `8908 → 8909`. Cần đăng ký, sở hữu, môi trường và mô hình thường trú hiện có. Máy làm việc là DESKTOP-9UBMI3J, khác máy7B phòng thí nghiệm từ xa. Có tệp/trang không chứng nhận mọi mô hình sẵn sàng. HTTPS công khai không phải điều kiện nộp cục bộ.

## ROI và bản đã lưu

X/Y/rộng/cao theo pixel gốc. Chỉnh vị trí/kích thước/từng cạnh rồi xác nhận rõ ràng. Giữ khóa, yêu cầu chưa rõ, phiên bản cũ và bản sửa báo cáo chưa lưu; không chặn mũi tên khi nhập chữ. DEMO chỉ xuất bản lưu đã chọn; đổi ảnh/ngôn ngữ/phiên bản/trạng thái sửa trong lúc tạo bất đồng bộ thì không tự tải tệp cũ. Giới hạn32 ROI/128 trang; vượt hạn báo lỗi, không xuất thiếu như thành công. Kết nối thật giữ kết luận/kết quả/phiên bản và nội dung người viết gốc.

## Chứng cứ và giới hạn

Chứng cứ candidate1/008 kiểm tra nối nóng từ thư mục mới chỉ thuộc phiên bản đó. Luồng chính xác nhận hai GET PDF KO/VI trả200 và đọc cấu trúc tệp của kết quả Thread đã lưu `/saved-reports` mục1/R1. **Đây là dùng lại kết quả cũ, không phải kiểm tra Thread thường trú mới hoặc xác minh trình xem PDF bằng Computer Use.** Ví dụ DEMO009 không thay kết quả thật.

Công việc staging này không thao tác GUI, quay, tải/mở PDF, kiểm tra mô hình mới hay nghiệm thu ZIP cuối. Luồng chính phải nối biên nhận thực tế cuối riêng. Không tuyên bố cài backend PC mới độc lập, hiệu năng/chứng nhận nhà máy hoặc hoàn tất đám mây. Đóng tab vẫn giữ mô hình/dịch vụ bình thường; không điểm vào nào dừng/khởi động lại/nạp lại mô hình hoặc đổi quyền.

## Tệp và nguồn

`demo/` chứa frontend/PDFv2 độc lập và ảnh công khai/logo nhúng. `settings.json` pin14 tệp gói, gồm HTML đã chỉnh cho gói; `settings-live008.json` pin năm tài sản008 gốc. Không trộn hai cấu hình. Gói mã nguồn có `source/` là mã thật để kiểm tra, `source-templates/` là bản không thực thi đã bỏ đường dẫn/định danh/tham chiếu đăng ký riêng. SHA gốc khác SHA bản sao; không phải trình cài cold-start.

`samples/Public-connectivity-demo-AMF-800x680.png` là ảnh biến đổi giữ tỷ lệ/thêm nền đen từ DEV đã tiếp xúc: SoliDAIR, Panagiota Moraiti and Panagiotis Mavridis (2026), https://zenodo.org/records/20644228, CC-BY-SA-4.0. Giấy phép/mô tả đổi ở `samples/`. Không xác nhận sản phẩm AMF nhà máy, GT lỗi, độ chính xác hoặc chứng nhận nhà máy. Quay các ngôn ngữ dùng cùng ví dụ/phân tích lưu, không suy luận lại chỉ để quay.

Logo M&C: http://mnc-electronics.com/ko/img/logo.png và http://www.mnc-electronics.com/. Tham khảo thị giác: https://www.firecrawl.dev/. Không kèm ảnh riêng công ty/đồng đội/3CAD, xem trước cũ, quay QA, trọng số/head/bank, môi trường, thông tin xác thực, đăng ký riêng hoặc sổ vận hành. Giữ mã gốc, active008, tài sản009 gốc và ZIP hiện có.
