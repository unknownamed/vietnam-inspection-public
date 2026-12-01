# 선정7B 한 원인 점수 개선 확인 · 3×3 평균 정책 미채택

2026-10-17에 보존된 CAL 지도만 먼저 보았다. 정상 CAL 최대점은 국소적인 높은 patch에 영향을 받았지만 이를 완화하면 불량 신호도 사라지는지 확인할 필요가 있었다. DEV 새 결과 전에 **3×3 local mean·reflect 경계·지도 MAX·제품별 정상 CAL64 MAX·strict `>`** 한 정책을 고정했다. 다른 kernel·임계값을 탐색하지 않았다.

| 같은 노출 DEV32 | 원 TP/FN/FP/TN | 새 정책 TP/FN/FP/TN |
| --- | --- | --- |
| Casting · 원본512 | 14 / 2 / 0 / 16 | **11 / 5 / 0 / 16** |
| MPDD white · 원본1024 | 10 / 6 / 0 / 16 | **0 / 16 / 0 / 16** |

Casting AUROC는0.98046875→0.9140625, MPDD는0.96875→0.8984375로 낮아졌다. MPDD 원 semantic 마스크의 평균 IoU·GT 픽셀 재현율은0이며 예측 양성 픽셀이 없어 정밀도는 **미산출(null)** 이다. instance bbox나 유형 성능으로 바꾸지 않았다.

정상 CAL 최고점 사진의 3×3 평균 MAX 감소는 MPDD37.64%, Casting45.34%였다. 정상 극값이 줄어도 결함 증거가 더 손실돼 이 정책은 중단한다. 현재 모델·API·UI의 원 MAX/CAL 정책은 교체하지 않는다. 이것을 모델 계열의 성능 상한이나 CAL 극값이 미검출의 유일 원인이라는 증거로 해석하지 않는다.

원 CAL/DEV 지도 **192개**를 CPU **0.484초**에 처리했다. 새 모델 forward·학습·SSH·전송·데이터/분할 변경은 **0**이다. 기존 CPUsite를 사용했고 환경을 설치·변경하지 않았다. 첫 NumPy import 실패는 입력0/forward0으로 보존했다. 원 MPDD 픽셀 카운트 재검산은 기존 qualified 결과와 일치했다. 완료한 모델 평가를 재실행하지 않았다.

계획 SHA `6474a63a77d71e3cd290e279222d17ea773f75d33e6ce2aee225d944a5e4cc4b`, 비교 원장 `qa-output/dino7b-spatial-score-v1/Root-comparison-v1.json` SHA `b0efdd0c3c3738e8141f995b89a2ec402ec113325ea46b5d9e971c7a23b5ae07`. 실패·비용·노출·원 결과를 보존하고 근거 없는 재시험과 인접 정책 sweep은 하지 않는다.
