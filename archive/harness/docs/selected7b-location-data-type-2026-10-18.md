# 선정7B 위치·관련 TRAIN 확대·유형 평가 · 2026-10-18

L(위치 문맥), D(관련 TRAIN 확대), T(지원 유형)는 독립 실행 경로다. 게시나 화면 완성을 계산의 선행조건으로 두지 않았다. 기존 Casting A512 API12·선정7B와 원95%검출/2%오탐·원GT 위치재현율/정밀도90%·지원유형 macroF1.90 목표를 유지한다. Casting 이미지 성적을 위치·유형 달성으로 확대하지 않는다.

## L · TRAIN crop 문맥 한 변경

원 TRAIN43장·GT56개를 유지하고 양성 crop 문맥만 바꾼 native-grid 특징45회를 실제 완료했다(worker140.220초·parent161.406초). 두 소유 정리·source-post·SSH 종료를 확인했다. 별도 CPU fresh head200도 parent7.953초에 완료했다. 특징 추출과 head optimizer 갱신은 구분한다.

후속 cached864 평가 시도는 PSI full0.73%가 보호기준0.5%를 넘어28.375초에 우리 작업부터 중단했다. 당시 RAM80.605GB·IO peak full5.68%·낮은 CPU 부하를 기록했다. 종료 후 원격 inventory에서 완료 지도/metadata0개를 확인했다. 이는 저장된 평가완료0의 확인이며 모델 성능0점이나 실제 미검출 판정이 아니다. 실패·부분비용·학습 checkpoint는 보존한다.

L45 실행 원영수증: `qa-output/surface7b-native-grid-execution-v1/00000000-0000-4000-8000-9acb0b0af0a5.json`.

## D · 관련 thread 원 TRAIN 양성 확대

provider 정의·역할을 확인한 thread part4의 원 TRAIN 양성10장·bbox20개만 추가했다. 기존43장/56GT에서53장/76GT, 양성행2795에서5841로 늘렸고 음성행30464·원 통계·seed·fresh200회는 유지했다. CAL/DEV를 학습으로 바꾸거나 미상 사진을 정상으로 만들지 않았다. 이는 제품/촬영조건이 맞는 관련 양성 확대의 한 비교이며 전체 데이터량 효과와 다른 조건을 섞어 해석하지 않는다.

새 native1024 특징20회를 parent110.390초에 완료했고 별도 CPU head200은8.063초에 완료했다. 특징 추출 완료와 실제 head 학습 완료는 평가 성능 완료를 뜻하지 않는다. 원영수증은 `qa-output/surface7b-thread-expansion-positive20-v1/00000000-0000-4000-8000-f88e7e90aa58.json`, `qa-output/surface7b-thread-expansion-local-head-v1/owned-training-completion-v1.json`이다.

## L/D · 같은 원GT 채점 완료, 두 변경 미채택

원 CAL/DEV 특징864개를 한 번 읽고 두 final200 head의1728 tile를458.265초에 평가했다. 추가 본체 forward·optimizer는0회다. 같은 정상 CAL64 MAX·strict `>`로 L cut24.5377197265625, D cut24.640064239501953을 정했으며 DEV로 선택하지 않았다.

| 같은 DEV32·원20bbox | 기존 uniform head | L 문맥 변경 | D 관련 TRAIN 확대 |
|---|---:|---:|---:|
| TP/FN/FP/TN | 1/11/0/20 | 1/11/0/20 | 1/11/0/20 |
| AUROC | 0.7541666667 | 0.7708333333 | 0.7500000000 |
| 원bbox 위치 매칭 | 0/20 | 0/20 | 0/20 |
| 예측박스·정밀도 | 1·0/1 | 1·0/1 | 1·0/1 |

native200/common5 모두 IoU≥0.5·최대1:1·잘림0이다. L의 순위 지표 소폭 상승에도 실제 검출·위치 개선이 없고 D도 개선이 없어 사전 gate는 둘 다 실패했다. 두 변경을 채택·연장하지 않고 같은 레시피 반복·DEV cut sweep·새 모델계열 탐색으로 대체하지 않는다. 다음 위치 원인 진단은 보존 score·geometry를 사용한다. 위치 우선 과제는 미해결이다.

같은 회차 로컬 GT채점은12.672초·소유잔여0·source-post 성공이다. 원영수증은 `qa-output/surface7b-paired-head-eval864-v1/Root-L-score-v1.json`(SHA256 `ddc22c9f7d42b529dea9535aa8bf8fa0ed3644984c218e1400630eae66582f01`), `Root-D-score-v1.json`(SHA256 `b6f87c325381151b4f0eb1dafd805a1f3ab06db070a045a4f495ff3838f880cb`) 및 같은 폴더 `owned-CPU-score-both-completion-v1.json`이다. 원 최선·새checkpoint·이전 PSI 보호중단·모든 비용과 실패를 보존한다.

## T · GT ROI 조건부 유형 head 실제 학습·평가 완료

원 provider가 정의한 thread의 두 실제 유형을 확인했다. 원GT47개(20 TRAIN/27 DEV)의 GT-ROI512를 사용하는 조건부 비교다. 정답 ROI를 사용하는 유형 판별은 위치 검출을 해결한 end-to-end 성능이 아니다.

v2는 RGB 접두 해시 계약 불일치로68.218초·forward0회에서 실패했으며 원 실패를 보존했다. v3는 raw RGB 계약만 수정해47forward를91.031초에 완료하고 종료·정리를 확인했다. 원영수증은 `qa-output/type-oracleROI47-execution-v3/00000000-0000-4000-8000-f29a4a7205bd.json`이다. 별도 CPU v3의 FD ctime 및 v4의 exe Windows mode 검사 실패는 optimizer0회인 실행 전 실패로 보존했다. v5는 안정적인 파일형·SHA/FD 입력검사로 최소 수정한 새 소스에서 fresh head200을 실제 학습했다. weight/bias 각각200 optimizer step, full-batch TRAIN20 ROI(원10사진·유형별10ROI)의 유형별2000노출을 기록했다. 실제 child4.625초·parent5.265초이며 source-post 성공·소유 Job잔여0을 확인했다. 추가 backbone forward는0회다.

DEV27 ROI(원14불량사진·유형0=10/유형1=17)의 혼동행렬은 `[[10,0],[2,15]]`(행=정답·열=예측), 정확25/27·조건부 macroF1 **0.9232954545**다. 유형0은 “표면까지 이어진 나사산 결함”(provider `thread_defect_extending_onto_surface`), 유형1은 “나사산에만 있는 결함”(`thread_defect_only`)이다. provider PDF의 두 정의를 확인했다.

| 원 유형 | Precision | Recall | F1 |
|---|---:|---:|---:|
| 0 · 표면까지 이어짐 | 0.833333 | 1.000000 | 0.909091 |
| 1 · 나사산에만 있음 | 1.000000 | 0.882353 | 0.937500 |

TRAIN-only prior가 고른 class0 대조군 macroF1은0.2702702703이다. 사전 기준 macroF1≥0.70·각 유형 recall≥0.5·대조군 대비≥0.1은 통과했으나 자동 추가학습은0회다. 50/100/200 checkpoint를 보존하고 final200만 평가했으며 학습률 sweep은0회다. 정답 위치 ROI가 제공된 조건부 유형 지표가0.90을 넘은 결과이며 실제 검출부터 연결한 지원유형 macroF1·typed location은 미측정(null)이다. 제품/API·기본모델을 자동 교체하지 않는다.

원 Thread DEV32 코호트는 불량14장·정상18장이며 이 비교는 불량사진의 원 GT ROI27개만 사용했다. 정상18장의 ROI를 발명하거나 조건부 분모에 넣지 않았다. 최종 결과는 `qa-output/type-oracleROI47-CPU-v5/actual-CPU200-v1/head200/result-v1.json`(SHA256 `504c4246bb8fc4ab9e0decc5202b398b37a41c88d7063a8942df6f65611735ec`), 종료 기록은 `qa-output/type-oracleROI47-CPU-v5/actual-CPU200-v1/completion-v1.json`이다.

기존 MPDD binary 검출을 원 유형별로 나눈 값은 scratches4/8·semantic IoU0.093415, painting6/8·IoU0.306795, 정상 오탐0/16이다. 이는 유형별 불량 검출의 층화 결과이며 유형 예측 macroF1이 아니다. GT가 없는 위치·유형 정답은 만들지 않는다.

## 보존과 게시 범위

위치 개선과 지원 유형 성능은 계속 해결할 과제다. 독립 FINAL·촬영/세션 독립·전체 제품·실제공장 자격과 운영 자동교체를 주장하지 않는다. 활성·동결 소스·원 사진/GT·분할·평가제외·최고 저장물·실패/비용은 보존한다. 이 결과는 의미 있는 게시에 사용하며 진도만으로 같은 내용을 반복 커밋하지 않는다. 실행물·원사진·GT·runtime 산출물은 게시하지 않는다.

## 공유 평가 자료 v3

공유 폴더 root 링크를 유지한 v3는389장·논리 ZIP11개다. 새 Thread32장 ZIP1개만 올렸고 원v2/357장과v1은 원ID/바이트를 보존해 이전 버전으로 보관했다. 원ZIP 재업로드는0이며 새파일 익명 다운로드 SHA를 확인했다. `qa-output/evaluation-sharing-v3/Drive-v3-promotion-readback-v1.json`이 실제 승격 후 확인 증거다. 이 자료는 노출된 개발 평가용이며 TRAIN/REF/CAL 또는 새 미사용 최종시험으로 바꾸지 않는다.

## Kết quả và phạm vi kiểm chứng

Ba nhánh L (ngữ cảnh vùng ảnh), D (bổ sung dữ liệu TRAIN liên quan) và T (loại lỗi) được thực hiện độc lập với việc xuất bản và giao diện. Mô hình7B đã chọn và API Casting A512 được giữ nguyên.

L đã hoàn tất45 lượt trích xuất đặc trưng và200 bước cập nhật head. Một lần đánh giá sau đó dừng theo quy tắc bảo vệ máy chủ khi PSI full vượt0,5%; không có bản đồ đánh giá hoàn tất được lưu. Đây không phải điểm hiệu năng bằng0. D bổ sung10 ảnh TRAIN dương tính/20 hộp GT, đưa tổng lên53 ảnh/76 GT, và hoàn tất20 lượt trích xuất đặc trưng cùng200 bước head. Lần chạy PAIR đã đọc864 bộ đặc trưng lưu sẵn và tính1728 tile cho hai head trong458,265 giây. Điểm GT đã hoàn tất: cả L và D đều TP1/FN11/FP0/TN20, khớp vị trí0/20, một hộp dự đoán với precision0/1. AUROC lần lượt0,7708333333 và0,75 so với mức gốc0,7541666667. Cả hai không đạt tiêu chí chọn trước; không áp dụng hoặc kéo dài cùng công thức. Chấm GT CPU mất12,672 giây, không còn tiến trình sở hữu và kiểm tra nguồn sau chạy đạt. Chẩn đoán vị trí tiếp theo dùng score và hình học đã lưu.

T dùng vùng ROI lấy từ vị trí GT:20 ROI TRAIN từ10 ảnh và27 ROI DEV từ14 ảnh lỗi. Hai loại do nguồn xác nhận là lỗi ren lan lên bề mặt và lỗi chỉ ở ren. Head mới được cập nhật200 bước; kết quả DEV đúng25/27, ma trận nhầm lẫn `[[10,0],[2,15]]`, macroF1 có điều kiện0,9232954545. Đây là đánh giá phân loại khi đã biết vị trí lỗi. MacroF1 loại lỗi của toàn bộ quy trình phát hiện và chỉ số định vị kèm loại lỗi vẫn chưa được đo. Không tự động tăng ngân sách huấn luyện hay thay mô hình/API sản phẩm.

Bộ dữ liệu đánh giá chia sẻ v3 có389 ảnh/11 ZIP logic; chỉ tải lên một ZIP Thread mới. Liên kết thư mục gốc và ID/byte của các phiên bản cũ được giữ lại. Đây là dữ liệu DEV đã được tiếp xúc, không phải FINAL độc lập. Các mục tiêu phát hiện95%, báo lỗi trên ảnh bình thường≤2%, recall/precision vị trí90% và macroF1 loại lỗi0,90 được giữ nguyên. Chưa xác nhận đạt toàn bộ mục tiêu hoặc đủ điều kiện sử dụng tại nhà máy.
