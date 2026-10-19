# Giới thiệu dịch vụ và hướng dẫn sử dụng

[한국어](overview.ko.md) · [Trang chính](../../README.md) · [Nút và hoạt động bên trong](architecture.vi.md) · [Kết quả đo](performance.vi.md)

## Dịch vụ làm gì?

Đây là dịch vụ chạy cục bộ để người vận hành chọn vùng kiểm tra trên ảnh linh kiện M&C, xem kết quả của mô hình và lập báo cáo. Hệ thống kết nối cấu hình dựa trên DINOv3-7B của chúng tôi và mô hình AMF/ANMF của thành viên trong nhóm trong cùng một quy trình. Mô hình thị giác cung cấp kết luận, vị trí và loại lỗi được hỗ trợ. Tác nhân Codex của sản phẩm dùng các kết quả thực tế cùng căn cứ để soạn nguyên nhân có thể xảy ra, biện pháp và nội dung Hàn/Việt. Mã chương trình kiểm tra nội dung, lưu phiên bản và tạo PDF.

## Tải xuống và chạy

**Tải một ZIP từ [bản phát hành để nộp](https://github.com/unknownamed/mnc-inspection-release/releases/tag/mnc-local-submission-v1).** Kèm mã chạy/giao diện, cài phụ thuộc cố định, head đã huấn luyện và tài sản mô hình của nhóm, cấu hình mẫu, ảnh công khai được phép và hướng dẫn Hàn–Việt.

Mô hình nền lớn dùng `facebook/dinov3-vit7b16-pretrain-lvd1689m`, revision `b80367753773648a6793235ab9c65cdbb029506f`; tải về hoặc dùng cache máy chủ đã chuẩn bị cùng phiên bản. Không kèm phần nền khoảng 25 GiB, tài khoản, mật khẩu hoặc token.

Giải nén vào đường dẫn ngắn như `C:\MNC`, làm theo `README.vi.md` ở gốc ZIP để chuẩn bị Python 3.12, kết nối máy chủ/GPU và đăng nhập Codex. Cài bằng `Setup.cmd --settings "C:\outside\settings.json"`, sau đó dùng `Start.cmd`. Kết thúc bằng `Stop.cmd` để đóng phiên của gói. Hỗ trợ PC Windows chỉ định và máy chủ phòng thí nghiệm đã đăng ký.

Đã cài vào thư mục mới nhưng khởi động mô hình mới bị dừng theo bảo vệ I/O của máy chủ. Công bố không kiểm thử thêm, không tuyên bố toàn bộ khởi động thành công. Xem [phạm vi và giới hạn đã biết](installation-status.md).

## Quy trình sử dụng thực tế

1. **Chọn sản phẩm, mặt chụp và phiên bản chuẩn.** Chọn bộ ROI đã lưu hoặc chuẩn bị chuẩn mới.
2. **Đăng ảnh.** Chọn ảnh được hỗ trợ và xem hướng dẫn chụp. `Surface-demo.png` và `Thread-demo.png` là ví dụ công khai kèm trong gói.
3. **Chỉnh nhiều ROI.** Đặt số và tên cho từng vùng. Điều chỉnh bằng chuột, cảm ứng hoặc số X/Y/rộng/cao; kiểm tra ảnh phóng to. ROI lấy từ chuẩn cũ vẫn cần được kiểm tra cho ảnh hiện tại.
4. **Xác nhận rõ ràng.** Phân biệt áp dụng cho ảnh hiện tại với lưu thành chuẩn mới. Chỉ lưu ROI chưa có nghĩa đã xác nhận để kiểm tra.
5. **Chạy kiểm tra.** Dùng ảnh và ROI đã xác nhận với mô hình hiện hành. Khi đang xử lý, xem trạng thái của yêu cầu gốc; không gửi lại kiểm tra hay tạo nội dung chỉ vì tra cứu chậm.
6. **Xem kết quả và căn cứ.** Đối chiếu ảnh gốc, vùng phóng to, loại lỗi được hỗ trợ và lý do. Không sao chép kết luận toàn ảnh thành kết luận độc lập cho mọi ROI. Phần chưa xử lý hoặc ngoài phạm vi không được hiểu là bình thường.
7. **Tạo và sửa nội dung nguyên nhân/biện pháp.** Rà soát nội dung Hàn/Việt do Codex soạn. Nguyên nhân là khả năng giải thích, chưa phải sự thật được kiểm tra vật lý. Có thể sửa ý kiến của người kiểm tra và lưu thành phiên bản mới.
8. **Mở lại bản lưu và xuất PDF.** Chọn đúng phiên bản, ngôn ngữ rồi bấm ‘Xuất PDF’. Nội dung đang sửa nhưng chưa lưu không tự đi vào PDF của bản lưu. Kiểm tra ảnh, ROI, kết quả, ngôn ngữ và phiên bản trong tệp tải xuống.

Đổi ROI làm mất hiệu lực liên kết của kết quả/nội dung hiện tại và cần xác nhận, kiểm tra lại. Lịch sử kiểm tra và báo cáo cũ vẫn được giữ.

## GIF giao diện cục bộ

![Các màn hình kiểm chứng Surface thực tế](../media/local-surface-flow.gif)

Ghi liên tục thao tác trình duyệt thực tế, không thêm tiêu đề hoặc phụ đề: chọn hai ROI, đổi ngôn ngữ và đọc kết quả đã lưu. Kiểm tra gốc đã hoàn tất trước đó với 9 lượt trích đặc trưng; bản ghi này không chạy suy luận lại.

![Giao diện Thread đã lưu thực tế](../media/local-thread-report.gif)

Một ảnh giao diện đã lưu của trường hợp Thread riêng; không phải bản ghi thao tác liên tục hay cùng trường hợp Surface. [Nguồn và phạm vi](media-provenance.md).

## Phạm vi kiểm chứng và kết nối

30 ca chức năng cục bộ bắt buộc đã đạt bằng chứng thực tế tích lũy: thiết lập/chạy/dừng/mở lại; ảnh/ROI; kiểm tra thực; sửa/lịch sử; tải PDF KO/VI trực tiếp và rà soát mọi trang; lỗi/hủy/yêu cầu liên tiếp. Điều này không có nghĩa mô hình đã đạt mục tiêu hiệu năng trên mọi ảnh. Hồ sơ ổn định gốc được giữ làm tham chiếu; hướng dẫn tiếng Việt này trình bày phạm vi tương ứng.

**Trang triển khai và trình diễn: [mnc-inspection-demo.pages.dev](https://mnc-inspection-demo.pages.dev/)**

Đây là địa chỉ triển khai do người dùng cung cấp. Lần thêm liên kết này không triển khai mới, khởi động mô hình hoặc thử kết nối kiểm tra/báo cáo.

30 hạng mục tích lũy thuộc bản phát hành trước; không phải toàn bộ chức năng ZIP cài mới đã được kiểm chứng.
