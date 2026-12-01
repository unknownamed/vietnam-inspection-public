# 선정7B full-pool 학습 목적 비교 · 2026-10-18

이 비교는 Surface 미검출·위치 부족의 후속 제한 실험이다. 기존 v22 L/D 미채택·T 정답ROI 조건부25/27·macroF1 0.9232954545와 Casting A512 API·모든 최선 저장물을 유지한다. 공유 v3나 이전 문서 본문을 다시 쓰지 않는다.

## 보존 TRAIN 점수 진단

원 고정 head와 같은 수학으로 TRAIN/REF 특징33,259행을 CPU2에서 점수화했다(child wall3.546초·parent3.938초·process CPU4.484375초). 새7B forward·optimizer 갱신은0회다. 원 CAL cut23.4433에 비해 TRAIN/REF 음성 최대21.9464, REF 음성 최대11.2968이다. 양성2,795행 중605행만 원cut을 넘었고 원TRAIN GT56그룹 중23개·불량43사진 중13장에만 cut 초과 양성 patch가 있었다.

이는 고정 head의 조건부 patch 점수 지지 범위이며 TRAIN bbox 검출 채점이나 원인의 확정은 아니다. 보존 DEV 진단도 원20GT 중19개에서 cut 초과 patch가 없었고, 유일한 TP 사진의16×16 예측박스는 GT 안에 있으나 IoU0.262였다. 모든20GT에 대한 grid oracle 가능성은 실제 달성 성능이 아니다. 원진단은 `qa-output/surface7b-TRAIN-margin-summary-v1/Root-TRAIN-vs-CAL-margin-interpretation-v1.json`이다.

## 실제 matched 학습 완료

`configs/training/surface7b-fullpool-paired-head200-v1.plan.json`에 따라 full-pool patch BCE 대조군 B와 group MAX BCE G를 비교한다. 양성은 원GT56 bag, 음성은 REF정상32사진과 양성TRAIN43사진의 GT밖 음성 patch group을 합친75 bag이다. 두 목적 모두 같은 원33,259행·고정 TRAIN통계·fresh 동일초기화·AdamW200회·행forward노출6,651,800회를 유지했다. 실제 optimizer는 각200회·합계400회다.

로컬 CPU4/private4GiB에서 실제 학습을 완료했다(parent19.5초·child wall18.937초·process CPU60.8125초). 원특징544,915,456바이트를 한 번 읽었고 소유잔여0·source-post 성공을 확인했다. 종료 기록은 `qa-output/surface7b-fullpool-paired-local-head-v1/owned-training-completion-v1.json`이다. 새7B 적재·본체 forward는0회이며 본체 적응이 아닌 판정 head 학습이다.

과거 minibatch head는 양/음성 각51,200 draw였으므로 과거 결과와의 차이를 목적함수 하나의 효과로 해석하지 않는다. 같은 full-pool 행노출의 B/G 간 비교가 matched 대조다. 서로 다른 목적함수의 loss 숫자는 비교 가능한 성능 점수가 아니다.

## 같은 평가 완료 · B/G 모두 미채택

같은 CAL64/DEV32(불량12/정상20)·원20bbox에서 B/G final200만 채점했다. 정상CAL64의 MAX·strict `>`로 각 cut을 정했으며 DEV로 cut이나 checkpoint를 고르지 않았다.

| 지표 | full-pool patch BCE B | group MAX BCE G |
|---|---:|---:|
| TP/FN/FP/TN | 1/11/0/20 | 1/11/1/19 |
| 정상 오탐 | 0/20 | 1/20 (5%) |
| AUROC | 0.7458333333 | 0.8208333333 |
| CAL cut | 27.517194747924805 | 4.382104396820068 |
| 원bbox 매칭 | 0/20 | 0/20 |
| 예측박스·정밀도 | 1·0/1 | 2·0/2 |

위치는 native200/common5 모두 원GT·IoU≥0.5·최대1:1 채점이다. G는 AUROC가 높지만 미검출11개·위치0/20은 같고 정상오탐이5%로 악화됐다. 두 실험 모두 사전 TP≥2/12·FP0/20·bbox≥1/20 gate를 통과하지 못했다. 채택·추가학습 연장·DEV cut sweep을 하지 않고 기존 최선과 새checkpoint를 보존한다. 이는 이 제한 목적함수 비교의 실패이며 모델 계열의 상한을 증명하지 않는다.

## 원 보호중단·잔여만 이어가기·정리

원 연구실 CPU4 job `00000000-0000-4000-8000-3054ba1e709b`는354.828초에 host memory PSI full1.63%>0.5%로 우리 작업부터 중단했다. 당시 RAM48,208,744,448바이트·마지막 우리 점유1,250,025,472바이트·IO PSI2.48%·CPU PSI1.83%를 기록했다. 두 소유부재·source-post·SSH 종료를 확인했으며 원 failed·비용·실제 전체호출수 unknown은 그대로다. 후속 관측의 memory PSI4.81%·IO12.58%도 보존하며 RAM 용량 부족의 확정 증거로 바꾸지 않는다.

종료 후 읽기 전용 검증에서 B769/G768=1,537개 지도가 유효했고 CAL576/head는 모두 완료됐다. 재입장 전 memory PSI0.03%·IO0.05%·가용 RAM48,078,462,976바이트로 낮아진 것을 확인한 뒤 같은 보호 기준으로 tail을 시작했다. 새 missing-only tail은 고유 DEV특징96개(약6.44GB)를 한 번 읽고 B95/G96=191 head호출만70.203초에 완료했다. CAL 반복·7B 적재/forward·optimizer는0회다. 1,537+191=1,728개 고유지도·head별864 coverage를 집계하고 같은 원GT를 별도 CPU11.969초에 채점했다. 고유지도 합계를 원실제·누적 호출 정확수로 주장하지 않는다. 모든 해당 소유 작업·잔여 점유 정리와 source-post·SSH 종료를 확인했다.

최종 영수증은 `qa-output/surface7b-fullpool-paired-head-eval864-v1/Root-B-score-v1.json`(SHA256 `e63ae538a4422abe8a932e0a0879d0d16f0aa536be05298b20341abcc2f66730`), 같은 폴더 `Root-G-score-v1.json`(SHA256 `08e670e9ce702a50b637ef5ded8eb5a5edc6495811049e9ff965a869718a97f5`)이다. 원 부분검증 `Root-closed-partial-inventory-v1.json`과 `missing-tail-manifest-v1.json`도 보존한다.

원95%검출/2%오탐·위치90%재현율/정밀도·지원유형 macroF1.90 목표를 유지한다. 위치 과제는 미해결이다. 이전 T 정답ROI 조건부25/27·macroF1 0.9232954545는 end-to-end 유형/위치 미측정과 구분하고 Casting A512 이미지 API·공유v3를 변경하지 않는다. 새 ZIP 업로드는 없다. 독립FINAL·전체목표 달성·공장 자격·제품 자동교체를 주장하지 않는다.

## Phạm vi và kết quả hiện có

Phân tích điểm TRAIN/REF của head cố định cho thấy605/2.795 patch dương tính vượt ngưỡng CAL cũ; chỉ23/56 nhóm GT và13/43 ảnh lỗi có patch vượt ngưỡng. Đây không phải điểm định vị bbox trên TRAIN hoặc bằng chứng nhân quả. Grid oracle không phải hiệu năng đã đạt.

Đã huấn luyện thực tế hai head mới: B dùng patch BCE trên toàn bộ pool, G dùng group MAX BCE. Cả hai giữ33.259 hàng gốc, cùng chuẩn hóa/khởi tạo và200 bước AdamW mỗi head, cùng6.651.800 lượt hàng forward. Tổng cộng400 cập nhật optimizer; không cập nhật backbone7B. Chạy CPU mất19,5 giây ở parent; đã kiểm tra nguồn và không còn tiến trình sở hữu. Lượng tiếp xúc khác head minibatch cũ nên chỉ so sánh B/G là đối chứng khớp điều kiện. Loss của hai mục tiêu không phải thước đo hiệu năng tương đương.

Lần đánh giá gốc dừng bảo vệ sau354,828 giây vì memory PSI full1,63% vượt0,5%. Giữ nguyên trạng thái failed và tổng số lời gọi thực tế chưa rõ. Đã xác minh1.537 bản đồ hợp lệ. Tail mới chỉ đọc96 đặc trưng DEV và tính191 lượt head còn thiếu trong70,203 giây, không lặp CAL hoặc chạy7B/optimizer. Tổng1.728 bản đồ duy nhất được chấm GT CPU trong11,969 giây; đã dọn dẹp toàn bộ tiến trình sở hữu.

Trên cùng DEV32 (12 ảnh lỗi/20 ảnh bình thường), B đạt TP1/FN11/FP0/TN20, AUROC0,7458333333; G đạt TP1/FN11/FP1/TN19, AUROC0,8208333333. Cả hai khớp vị trí0/20 GT; B có một hộp sai, G có hai hộp sai. G tăng AUROC nhưng báo lỗi trên ảnh bình thường tăng lên1/20=5%, không cải thiện số lỗi bỏ sót hoặc vị trí. Cả hai không đạt tiêu chí đã định trước; không áp dụng hay kéo dài huấn luyện cùng cấu hình. Không kết luận giới hạn của cả họ mô hình.

Giữ nguyên mục tiêu, checkpoint tốt nhất, API Casting A512, kết quả loại lỗi có điều kiện25/27·macroF1 0,9232954545 và dữ liệu chia sẻ v3. Chỉ số loại lỗi/định vị end-to-end chưa được xác nhận. Không tuyên bố đạt toàn bộ mục tiêu hoặc đủ điều kiện tại nhà máy.
