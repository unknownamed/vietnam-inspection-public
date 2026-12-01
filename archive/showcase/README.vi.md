# Hệ thống kiểm tra M&C · final009

## Tải xuống trực tiếp

- **[Tải ZIP nộp · 2,64 MB](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-submission-final009.zip)**
- **[Tải ZIP trình bày · 1,25 GB](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/mnc-presentation-final009.zip)**

### Tải PDF báo cáo gốc

**[한국어 PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-ko.pdf)** · **[English PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-en.pdf)** · **[Tiếng Việt PDF](https://github.com/unknownamed/mnc-inspection-showcase/releases/download/final009/MNC-demo-R1-vi.pdf)**

Các PDF R1 hai trang này giữ nguyên byte đã kiểm tra, tương ứng bản ghi DEMO cuối. Phân biệt ví dụ DEMO đã chuẩn bị với kiểm tra mô hình thực. [Chi tiết báo cáo](REPORTS.md)

Đăng nhập tài khoản GitHub có quyền truy cập kho riêng tư. Các liên kết tải nguyên bản ZIP cố định.

[한국어](README.ko.md) · [English](README.en.md) · [Chọn ngôn ngữ](README.md)

![M&C inspection demo](media/overview.gif)

**DEMO009** độc lập nối chọn ảnh công khai, sửa/xác nhận ROI, kết quả ví dụ, sửa/lưu phiên bản báo cáo và xuất PDF. GIF tổng quan là bản xem trước độ phân giải thấp 5 fps của toàn bản ghi tiếng Anh. Giữ toàn thời gian gốc, không cắt, tăng tốc hay thêm lớp phủ.

[Video đầy đủ tiếng Hàn](media/ko/demo.mp4) · [Video đầy đủ tiếng Việt](media/vi/demo.mp4) · [Video đầy đủ tiếng Anh](media/en/demo.mp4)

## Tải và bắt đầu

[Release final009](https://github.com/unknownamed/mnc-inspection-showcase/releases/tag/final009) cung cấp `mnc-submission-final009.zip` (2.635.724 byte) và `mnc-presentation-final009.zip` (1.252.955.012 byte). Chỉ tên tài sản phát hành đổi sang tiếng Anh; byte ZIP cố định giữ nguyên. Kiểm tra danh sách tài sản Release để biết trạng thái đăng.

1. Giải nén ZIP nộp vào thư mục mới.
2. Trên Windows chạy `Start.cmd`, hoặc dùng `./Start.ps1 -CheckOnly` trong PowerShell để kiểm tra mã băm 14 tài sản DEMO và phụ thuộc tương đối. Khởi động mặc định mở tệp cục bộ `demo/demo.html`.
3. Chọn mẫu công khai → nhập mặt hàng/quy trình/người kiểm tra → đề xuất ROI DEMO → chọn/di chuyển/đổi kích thước góc hoặc cạnh/nhập số/điều chỉnh 1px hoặc bàn phím → lưu vùng → xác nhận rõ ràng → kiểm tra mô phỏng → kết quả ví dụ/ý kiến → lưu/đọc lại phiên bản báo cáo → xuất PDF.
4. Sửa ảnh/ROI vô hiệu hóa xác nhận/kết quả hiện tại nhưng giữ lịch sử báo cáo đã lưu. Đóng màn hình không dừng mô hình hay dịch vụ bình thường.

**Ranh giới kiểm chứng:** giải nén thư mục mới và CheckOnly tệp/mã băm đạt. Cùng 14 tài sản đã giải nén được thao tác/ghi hình thực tế bằng KO/VI/EN qua HTTP cục bộ chỉ đọc. Điều hướng trực tiếp `file://` của trình duyệt tác nhân bị chính sách URL chặn. Không khẳng định khởi chạy GUI lần đầu/cài backend hoàn chỉnh trên PC mới. README/PACKAGE-SCOPE trong ZIP giữ nguyên bản ghi lúc chuẩn bị; hướng dẫn này bổ sung phạm vi kiểm tra thực tế sau đó.

## Hệ thống của chúng tôi và mô hình thực tế

Luồng sản phẩm thực tế nối **ảnh/chuẩn/phiên bản ROI → xác nhận rõ ràng → mô hình hiện có/kết quả gốc → bằng chứng/tóm tắt → nội dung Codex sản phẩm → kiểm tra dữ kiện/phiên bản → báo cáo/PDF đã lưu**. Có mã API, ROI, ủy quyền, sở hữu/cách ly, bằng chứng và báo cáo. Phiên bản cũ không có nghĩa chạy đồng thời mọi phiên bản. Chỉ có mã nguồn không chứng minh DEMO này gọi Codex hay GPU.

DEMO009 dùng trạng thái bộ nhớ riêng và ví dụ chuẩn bị sẵn, không gọi mô hình/API/Codex. Loại, nguyên nhân có thể và hành động ví dụ không phải dữ kiện quy trình thực tế, nhãn chuẩn, xác suất hay hiệu năng. Không ghi đè luồng AMF/ANMF/7B độ chính xác gốc và lịch sử vận hành. Thread tái dùng R1 đã lưu; suy luận Thread thường trú mới đang hoãn/chưa kiểm chứng.

`Start-Live.cmd` tùy chọn nối UI 008 cục bộ hiện có trên máy chủ đã chuẩn bị. Không kèm trọng số, head, bank, môi trường, xác thực, đăng ký, sổ dữ liệu và máy GPU/từ xa. Gói nguồn không phải bộ cài tái tạo kiểm tra thực tế trên PC khác. DEMO HTTPS công khai trước đây đã đóng, không phải điểm vào hiện tại. Kho/Release chia sẻ tài liệu sản phẩm cục bộ.

## Kiểm tra, bản ghi và PDF

Cả ba ngôn ngữ ghi liên tục cùng009: trang chủ → ROI → kết quả mô phỏng → báo cáo đã lưu → trình xem PDF đã tải. Cảnh cuối là trang 1/2; cả hai trang mỗi PDF đã được xem trực quan riêng. Toàn bộ MP4/GIF/PNG đã giải mã, kiểm tra thời gian/SHA PNG và CRC/SHA từng mục ZIP đạt. Không khẳng định xem bằng mắt mọi PNG hay kiểm chứng DOM tự động trình xem blob gốc.

| Ngôn ngữ | Khung PNG/MP4 gốc | Thời gian gốc | GIF toàn bộ |
|---|---:|---:|---|
| KO | 521 | 88.694s | 521 khung / 88.700s |
| VI | 419 | 44.233333s | 10fps 442 khung / 44.230s |
| EN | 379 | 39.366667s | 10fps 394 khung / 39.370s |

Kích thước gốc 1898×1188. MP4 nén mất dữ liệu; GIF lượng tử hóa 256 màu/thời gian. GIF VI/EN lấy mẫu toàn thời gian, có giữ/lặp/chọn khung; MP4 và PNG giữ mọi khung gốc. Loại GIF trung gian lỗi/nhật ký nội bộ.

[PDF KO](media/ko/report-R1.pdf) · [PDF VI](media/vi/report-R1.pdf) · [PDF EN](media/en/report-R1.pdf). GIF toàn bộ và 1.319 PNG ở ZIP thuyết trình. Xem [danh mục toàn bộ tệp](FILES.vi.md) để biết vai trò/PTS gốc từng tệp và [FILE-MANIFEST.json](FILE-MANIFEST.json) để nối nguồn/SHA.

## Chỉ số hiệu năng mô hình

### Kết quả đo và tiến trình huấn luyện

![Kết quả đánh giá phát triển đã lưu](docs/charts/performance.png)

![Hàm mất mát TRAIN đã ghi](docs/charts/training-progress.png)

| Phạm vi đánh giá | Recall lỗi | Báo lỗi nhầm trên ảnh bình thường | Macro F1 loại lỗi có điều kiện |
|---|---:|---:|---:|
| Surface GTweighted200 · DEV32 đã phơi lộ | 3/12 · 25% | 0/20 · 0% | Chưa đo |
| Team AMF · 1.056 ảnh, quyết định gốc | 306/477 · 64,15% | 20/579 · 3,45% | Chưa đo |
| Team ANMF · 983 ảnh, quyết định gốc | 145/447 · 32,44% | 3/536 · 0,56% | Chưa đo |
| Casting A512 · DEV160 đã phơi lộ | 80/80 · 100% | 0/80 · 0% | Chưa đo |
| Thread T7 · 27 ROI GT được cấp | Không áp dụng | Không áp dụng | 0,961039 · có điều kiện ROI GT |

Đây là kết quả phát triển đã lưu với phạm vi đánh giá khác nhau, không xác nhận cùng byte mô hình đang thường trú hoặc chứng nhận nhà máy. Đường mục tiêu khác số đo. Biểu đồ huấn luyện chứa đủ 200 bước **loss TRAIN** của từng lần chạy độc lập; hiệu năng DEV tại checkpoint trung gian chưa đo. Loss giảm không chứng minh recall lỗi tăng. F1 Thread có điều kiện ROI GT, không phải F1 đầu cuối. Xem [chỉ số chi tiết](docs/METRICS.vi.md) để biết mẫu số, giới hạn và khác biệt giữa quyết định gốc với làm tròn.


Xem [hiệu năng và giới hạn mô hình](docs/METRICS.vi.md) theo mô hình, mặt hàng, phân chia, GT và mẫu số. Bản ghi DEMO không phải đánh giá mới; không bịa số thiếu. Phân biệt quyết định ảnh, loại có điều kiện, kết quả phát hiện-đến-loại và định vị semantic/instance. Giá trị chưa đo giữ nguyên chưa đo.

## Cấu trúc thư mục

```text
README.md / README.ko.md / README.en.md / README.vi.md
FILES.ko.md / FILES.en.md / FILES.vi.md
FILE-MANIFEST.json       # nguồn/SHA 299 tệp nộp + 9 bản xem trước chính xác
submission/              # nguyên 299 mục ZIP nộp
  Start.cmd / Start.ps1
  Start-Live.cmd / Start-Live.ps1
  demo/                  # DEMO009 độc lập
  source/                # nguồn hệ thống/ROI/báo cáo thực tế
  source-templates/      # mẫu đã loại/thay tham chiếu máy chủ
  samples/               # ảnh công khai/nguồn/giấy phép
media/overview.gif        # toàn thời gian tiếng Anh, xem trước 5 fps độ phân giải thấp
media/{ko,vi,en}/         # demo.mp4 / report-R1.pdf / preview.png
docs/                   # METRICS.ko/en/vi.md, data/, charts/
tools/render_charts.py    # aggregate JSON -> static PNG/SVG
CHARTS.md                # chart interpretation / reproduction
Release final009         # ZIP nộp gốc + ZIP thuyết trình đầy đủ
```

Ảnh công khai: SoliDAIR, Panagiota Moraiti và Panagiotis Mavridis (2026), [nguồn gốc](https://zenodo.org/records/20644228), CC BY-SA 4.0. Bản đổi giữ tỷ lệ trong 800×680 với viền đen và thêm ROI/báo cáo DEMO. Nguồn, thay đổi, điều kiện nằm trong `submission/samples/` và `public-sample/` của ZIP thuyết trình. Không cấp lại thương hiệu M&C theo giấy phép ảnh mẫu. Không đăng ảnh/bản gốc riêng công ty/nhóm, trọng số, môi trường, sổ vận hành gốc hay thông tin xác thực.

[Charts · 그래프 · Biểu đồ](CHARTS.md) · [Repository inventory](REPOSITORY-FILES.json) · [ZIP SHA-256](SHA256SUMS.txt)
