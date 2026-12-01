# Huấn luyện, đánh giá và kết quả đo thực tế

[한국어](performance.ko.md) · [Hướng dẫn dịch vụ](overview.vi.md) · [Trang chính](../../README.md)

## Đã huấn luyện những gì?

Cấu hình chính **giữ cố định phần thân DINOv3-7B đã được huấn luyện trước và huấn luyện head theo sản phẩm**. Không huấn luyện toàn bộ7B từ đầu hoặc cập nhật toàn bộ tham số. Harness ghi riêng việc trích đặc trưng, huấn luyện và đánh giá, giữ vai trò dữ liệu, lịch sử sử dụng, thất bại và chi phí.

| Đối tượng | Dữ liệu huấn luyện thực | Phương pháp |
|---|---|---|
| Casting | TRAIN512:256 lỗi,256 bình thường | Chuẩn hóa đặc trưng trung bình4096 chiều bằng thống kê TRAIN; Linear(4096,1), CPU AdamW200 bước cập nhật, lr0.001, weight decay0.01. Mỗi bước dùng toàn bộ512 ảnh |
| Surface | TRAIN43 ảnh,56 bbox gốc →55 crop native1024 | 2.795 hàng patch dương,14.080 hàng âm từ crop và16.384 hàng âm của REF32 với alias HEAD_TRAIN được khai báo. Head residual32 có trọng số GT,200 bước; cân bằng mất mát dương/âm50:50 và đóng góp mỗi GT |
| Loại lỗi Thread | TRAIN10 ảnh,20 ROI,10 ROI mỗi loại | Head200 bước trên đặc trưng có thêm25% ngữ cảnh; phân biệt hai loại khi đã biết vị trí |
| AMF/ANMF của thành viên nhóm | Tái sử dụng head đã được cung cấp | Không huấn luyện hay hiệu chỉnh lại ngưỡng trong lần đánh giá trực tiếp. Chưa xác minh số mẫu huấn luyện gốc nên không tạo số liệu |

Bbox của Surface là giám sát yếu; không biến chúng thành nhãn semantic mask mới. Thử nghiệm thích nghi thân B50 riêng dùng32 ảnh TRAIN cố định không nhãn, chỉ cập nhật4 tham số norm của khối cuối, tổng16.384 tham số, trong50 bước. Kết quả Casting không đổi nên giữ thân gốc cố định+A512 cho cấu hình chính.

## Phân chia đánh giá

| Vai trò | Cách sử dụng |
|---|---|
| TRAIN | Huấn luyện head, ghi lượng huấn luyện và số lần sử dụng |
| REF | Tham chiếu bình thường; alias dùng để học được khai báo riêng |
| CAL | Đặt ngưỡng bằng ảnh bình thường; Casting dùng logit lớn nhất của CAL128 với phép so sánh strict `>` |
| DEV | Đánh giá và so sánh cố định; dữ liệu phát triển đã lộ kết quả |

Casting chỉ đánh giá mô hình cuối sau200 bước, không quét checkpoint/ngưỡng theo DEV. DEV gồm32+128=160 ảnh duy nhất. Surface giữ CAL64 bình thường, DEV32 và20 bbox gốc. Đánh giá loại Thread dùng27 ROI chuẩn từ14 ảnh lỗi, số mẫu hai loại10/17, ma trận nhầm lẫn `[[10,0],[1,16]]`.

Đây là dữ liệu đánh giá phát triển đã được dùng nhiều lần. Chưa xác minh độc lập về vật thể và phiên chụp. CAL Casting giữ ghi nhận3 ảnh alias của TEST đã biết và khả năng TRAIN từng được sử dụng trước đây. Loại trùng byte không chứng minh loại bỏ mọi rò rỉ dữ liệu.

## Kết quả theo từng sản phẩm

Tỷ lệ phát hiện lỗi=TP/(TP+FN); tỷ lệ báo lỗi nhầm ảnh tốt=FP/(FP+TN). **Không gộp các hàng có tập mẫu khác nhau thành một độ chính xác chung của dịch vụ.**

| Cấu hình và phạm vi | TP/FN/FP/TN | Phát hiện lỗi | Báo lỗi nhầm ảnh tốt | Vị trí và loại lỗi |
|---|---|---:|---:|---|
| 7B của chúng tôi, Casting A512/head200, DEV160 | 80/0/0/80 | 100% (80/80) | 0% (0/80) | Chỉ có nhãn ảnh; chưa đo vị trí/loại |
| 7B của chúng tôi, Surface GTweighted200, DEV32 | 3/9/0/20 | 25% (3/12) | 0% (0/20) | Khớp2/20 vị trí chuẩn=10%; khung đúng2/3=66.67% |
| 7B Thread, **được cung cấp27 ROI chuẩn** | Không áp dụng chỉ số phát hiện ảnh | Không áp dụng | Không áp dụng | Đúng loại26/27=96.30%; macro F1 có điều kiện **0.961039** |
| 7B Thread, ngữ cảnh native, DEV32 | 14/0/2/16 | 100% (14/14) | 11.11% (2/18) | Khớp6/27 vị trí=22.22%; khung đúng6/63=9.52%; chưa đo F1 loại đầu cuối |
| Head thành viên nhóm chạy trực tiếp, AMF1056 | 306/171/20/559 | 64.15% (306/477) | 3.45% (20/579) | IoU trung bình mask gốc trên ảnh lỗi0.1534 |
| Head thành viên nhóm chạy trực tiếp, ANMF983 | 138/309/3/533 | 30.87% (138/447) | 0.56% (3/536) | IoU trung bình mask gốc trên ảnh lỗi0.0767 |

Vị trí được đếm bằng GT instance gốc, IoU≥0.5 và ghép tối đa1:1. IoU trung bình semantic mask không phải recall của khung. Điểm loại lỗi Thread với ROI chuẩn không phải điểm đầu cuối từ phát hiện→định vị→phân loại. 2.039 lượt forward trực tiếp của thành viên nhóm là đánh giá riêng, không cộng thành thành tích tự chạy của harness chính. Giữ chênh lệch AMF: báo cáo gốc307/477, chạy trực tiếp306/477, lệch1 ảnh.

Mục tiêu: phát hiện≥95%, báo lỗi nhầm≤2%, recall vị trí instance và precision khung đều≥90%, macro F1 loại hỗ trợ đầu cuối≥0.90. **Vẫn có phần chưa đạt hoặc chưa đo trên toàn phạm vi. 30/30 ca chức năng cục bộ không chứng nhận đạt các mục tiêu này.** Điểm thô, logit và AUROC không phải xác suất lỗi của từng ảnh.

## So sánh và phần cần cải thiện

DEV157 chung trước đây gồm35 ảnh lỗi,122 ảnh bình thường,59 GT; loại18 ảnh trùng byte với dữ liệu học R18 trước khi so sánh. R18: phát hiện31/35, báo nhầm47/122, vị trí35/59. Faster R-CNN R50:31/35,63/122,8/59. PatchCore WR50 whole320:1/35,6/122,0/59. Không ghép với Casting/Surface mới thành biểu đồ tăng hiệu năng vì khác tập mẫu.

Head AMF/ANMF đã học của thành viên nhóm và cấu hình7B tham chiếu bình thường của chúng tôi không phải hai head cuối cùng được huấn luyện trong cùng điều kiện. Sản phẩm kết nối engine đã kiểm chứng theo sản phẩm, không tự đổi mô hình sau so sánh.

## Thử nghiệm lượng tử hóa và độ trễ đã lưu

Các phép đo này không thay đổi độ chính xác số mặc định của bản ổn định. Thử NF4 trên RTX4070Ti12GB ghi nhận tải lạnh18.983 giây, suy luận đầu0.541 giây, các lần warm0.317/0.288/0.333 giây và cấp phát GPU tối đa khoảng4.80GiB. Đây chỉ là khoảng probe, không phải tổng thời gian chờ giao diện và báo cáo.

NF4 giữ head/ngưỡng CAL cũ trên DEV160 đạt TP80/FN0/FP1/TN79: báo nhầm1.25%, tăng1 ảnh so với BF16 nên không đạt điều kiện không suy giảm. Chính sách NF4 riêng chỉ hiệu chỉnh lại CAL128 cho80/0/0/80 trên cùng kết quả DEV đã lưu; đó là chính sách khác. INT8 gặp lỗi truy cập bộ nhớ khi tải; chưa tải xong,0 suy luận, chưa đo chính xác; không kết luận là OOM. Không chọn lượng tử hóa làm mặc định của bản ổn định.

Codex soạn báo cáo ghi nhận Surface14.333 giây và ANMF11.239 giây cho hai tiến trình riêng. Đây không phải độ trễ trung bình hoặc tổng thời gian đáp ứng dịch vụ. Mở lại/xuất PDF không tạo nội dung lần nữa. Công việc giới thiệu này không thực hiện huấn luyện, tìm chính sách/ngưỡng CAL hoặc lượng tử hóa mới.

## Hồ sơ chi tiết được giữ

- [Học7B, phản hồi và lượng tử hóa](../selected7b-train-response-and-local-quantization-2026-10-18.md)
- [Thread: số mẫu và ngữ cảnh native](../thread7b-normal8-native-context-2026-10-18.md)
- [Đánh giá chéo, chạy head gốc thành viên nhóm](../cross-team-evaluation-2026-10-18.md)
- [So sánh mô hình cơ sở](../model-comparison-results.md)
- [Phạm vi thích nghi thân B50](../casting-unlabeled-backbone-adaptation-2026-10-17.md)

Các hồ sơ gốc trên được giữ nguyên ngôn ngữ; tài liệu tiếng Việt này cung cấp đầy đủ phương pháp, số liệu và giới hạn tương ứng. Biên nhận chạy, dự đoán gốc, ảnh và GT được giữ nội bộ, không tải lên trong tài liệu giới thiệu.
