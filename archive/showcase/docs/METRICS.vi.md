# Số đo đã lưu của harness và mô hình

### Kết quả đo và tiến trình huấn luyện

![Kết quả đánh giá phát triển đã lưu](charts/performance.png)

![Hàm mất mát TRAIN đã ghi](charts/training-progress.png)


Các số liệu tái sử dụng đánh giá phát triển đã được tiếp xúc trước đây. Chúng không xác nhận byte của mô hình/head/chính sách hiện đang thường trú và không tự biến kết quả thí nghiệm tốt nhất thành hiệu năng sản phẩm hiện tại. Không huấn luyện, suy luận hay chấm GT mới. DEMO009 dùng ví dụ chuẩn bị sẵn, không thay thế phép thử hiệu năng. Tạm hoãn nạp thêm Thread; tái sử dụng kết quả/báo cáo đã lưu. Casting thuộc đường phán định ảnh cũ đã lưu, không chứng minh tính năng chọn mô hình hiện tại của DEMO009.

| Cấu hình và phạm vi đánh giá | Tỷ lệ phát hiện lỗi | Báo lỗi nhầm trên ảnh bình thường | Recall instance gốc / precision hộp | Macro F1 loại lỗi |
|---|---:|---:|---:|---:|
| Surface GTweighted200 · DEV32 (12 lỗi/20 bình thường) | 3/12 (25%) | 0/20 (0%) | 2/20 (10%) / 2/3 (66,67%) | Chưa đo |
| Thread T7 · 27 ROI GT/14 ảnh lỗi | Không áp dụng | Không áp dụng | Không áp dụng | 0,961039 · có điều kiện ROI GT (26/27) |
| Team AMF · phán định raw trực tiếp, 1.056 ảnh | 306/477 (64,15%) | 20/579 (3,45%) | Chưa đo / chưa đo | Chưa đo |
| Team ANMF · phán định raw trực tiếp, 983 ảnh | 145/447 (32,44%) | 3/536 (0,56%) | Chưa đo / chưa đo | Chưa đo |
| Casting A512/head200 · DEV160 (80 lỗi/80 bình thường) | 80/80 (100%) | 0/80 (0%) | Không có GT vị trí / không có GT vị trí | Không có GT loại lỗi |


Vị trí dùng GT instance gốc, IoU≥0,5 và ghép một-một, khác IoU mặt nạ semantic. IoU trung bình mặt nạ lỗi đã lưu của Team là AMF0,153385/ANMF0,076746; không đổi thành recall instance hoặc precision hộp. F1 Thread có điều kiện ROI GT đã cung cấp, hai loại được hỗ trợ có support GT10/17; không phải hiệu năng từ phát hiện đến phân loại hoặc nhận biết ảnh bình thường. DEV160 Casting gồm DEV32 cũ(16/16) và DEV128 bổ sung(64/64), không cộng lại32 ảnh cũ.

## Phán định raw và báo cáo làm tròn trước đây

Đánh giá trực tiếp Team dùng cùng phân chia gốc: AMF1.056+ANMF983=2.039 ảnh, là tập con của so sánh2.497 ảnh; không cộng hai tập. Giữ nguyên head/ngưỡng, ANMF raw có145/447, còn quy tắc notebook `round(score,4)>head_thr` cho138/447(30,87%). Giữ rõ chênh lệch7 quyết định. AMF trực tiếp raw và làm tròn đều306/477; chỉ báo cáo gốc trước đây là307/477(64,36%). Số lượng/mẫu số báo nhầm không đổi. So sánh2.497 ảnh gồm6 nhóm MPDD+AMF/ANMF và tái sử dụng một phần báo cáo cũ của đồng đội; không phải chạy mới toàn bộ engine2.497 lần. Đối chứng7B tham chiếu bình thường của chúng tôi cho AMF59/477,FP15/579 và ANMF15/447,FP1/536; điều kiện huấn luyện khác head chuyên biệt của đồng đội.

## Thí nghiệm riêng và mục tiêu

Thí nghiệm native-context Thread riêng đã lưu trên cùng DEV32(14 lỗi/18 bình thường) cóTP14/FN0/FP2/TN16, vị trí6/27, precision hộp6/63, F1 loại lỗi đầu-cuối null. Đây không phải sản phẩm Thread có điều kiện đã đăng ký hoặc kết quả Surface. Mục tiêu là recall≥95%,FPR bình thường≤2%, recall instance gốc và precision hộp đều≥90%, macroF1 loại hỗ trợ≥0,90. Phân biệt mục tiêu với số đo; chưa chứng minh đồng thời cả năm mục tiêu hoặc đủ điều kiện cho nhà máy/mọi sản phẩm. FP0 trên20 ảnh bình thường không chứng nhận FPR quần thể≤2%.

## Phạm vi tiến trình huấn luyện

[`data/series.json`](data/series.json) giữ toàn bộ200 bước loss của hai lần TRAIN riêng: Surface GTweighted residual32 và Casting A512. Surface dùng43 ảnh dương/56 GT,2795 hàng dương+30464 hàng âm mỗi bước, tổng6.651.800 lượt hàng optimizer. Casting dùngTRAIN512(256/256), tổng102.400 lượt ảnh. Backbone cố định; checkpoint cuối đều ở bước200. Loss giảm không có nghĩa hiệu năng phát hiện DEV tăng; chưa đo hiệu năng cùng GT ở checkpoint trung gian. Không nối hoặc nội suy hai lần chạy. Đồ thị mô tả bản ghi hiện có, không phải FINAL chưa từng sử dụng.


Source IDs / SHA-256

- `SURFACE-DEV32`: `ac05f5f8ac0b633980b5fc8ce7b290b70b720b81e001824f17da019bd34719a5`
- `THREAD-CONDITIONAL`: `6837610aa9da2632ff3499a642266ae553a5eecc145d0bc0e5195babe50ef4bd`
- `CASTING-A512`: `002e9b1c206f94f45f49fa42d8c30966b6610acca806ec5211b605c0458f0228`
- `TEAM-2039-RAW`: `46b484ee9cc38e343c87fb428ad16b3e1ce264c583a4a16b1bf077ac05447c29`
- `TEAM-2039-ROUNDED`: `704fbb4243b367255dfe8be5930736ce9896634fd8c0f163ed80380db8855944`
- `TEAM-2497-HISTORICAL`: `2a33a4d602c5b72fafc91522f5334ca8824bdae010dbb761ab9af2ca6078713f`
- `THREAD-NATIVE-EXPERIMENT`: `9de7dfdca896bb63d8a8226695baf6d50036f382d19cda131c6548e62812ac84`
- `SURFACE-TRAIN-200`: `74cb3bd246acc9e0791612dbc6c583ccbc500597a08e6202415c1d009caa0ee4`
- `CASTING-TRAIN-200`: `ee767ac365133358a3ab442d34c3273e2640ca5a85b78e93864d9b089a7c4575`
