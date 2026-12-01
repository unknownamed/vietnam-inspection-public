# GT기여도 Surface head의 관련 TRAIN 확대 비교

선정 원 정밀도 DINOv3-7B를 유지하고, 기존 GT기여도 residual32 head200에 **Thread 원 TRAIN 양성10사진/20GT의 3,046행만 추가**한 제한 비교다. 실제 학습·평가·같은 원 GT 채점은 끝났으며 사전 채택 기준을 통과하지 못해 채택하지 않았다. 같은 설정 연장·재학습·864 재평가·임계값 탐색을 하지 않는다.

## 고정한 조건과 실제 변경

원 Surface 양성43사진/56GT의2,795행과 음성30,464행, 원 TRAIN 평균/표준편차·초기화·seed·residual32 구조·AdamW200·정상/불량 목적 비율1:1을 유지했다. 기존 D10의 별도 고정 TRAIN 풀만 재사용했고 이전 L 문맥 대체행이나 옛 합본을 사용하지 않았다. 확대 후 양성53사진/76GT·5,841행, 총36,305행이다. positive GT 가중치 공식은 같은 `(양성행/GT수)/해당GT행수`다.

이는 데이터 확대의 고정200 비교이며 행 노출량까지 같지는 않다. optimizer 양성 노출은559,000→1,168,200, 음성6,092,800은 같아 총6,651,800→7,261,000이다. 양성609,200 추가 노출을 숨기지 않는다. 신선한 optimizer/RNG의 새 run이며 중단점 재개가 아니다. 정상 REF/CAL/DEV·원 GT·역할을 바꾸지 않았고 DEV를 TRAIN에 추가하지 않았다.

## 실행과 자원

| 실제 작업 | 배치·측정 | 완료 근거 |
|---|---|---|
| 새 head200 | 로컬 CPU4,33.468초,5개 파라미터 그룹각200갱신 | 별도 Windows Job 잔여0·source-post,50/100/200·optimizer/RNG 보존 |
| 같은 CAL/DEV 특징864 평가 | 연구실 CPU8–11/Torch3,379.437초 | 공식864지도+thread 비교 진단1회,두 소유/정리·source-post·SSH 종료 |
| 같은 원 GT 채점 | 로컬 owned CPU2,6.375초 | 평가 종료·정리 뒤 자동 실행,Job 잔여0 |
| 저장 scalar 진단 | 로컬 JSON 읽기만 | 원 score/학습/worker/정리 SHA 대조,추가ML·GT재채점0 |

연구실 입장 두 표본은 RAM82.484→82.426GB, CPU·메모리·IO PSI0이었고 실제 실행은 자원/보호 중단 없이 끝났다. private12GiB는 한도이며 실사용량이 아니다. 진행 관측118지도 시점의 cgroup memory.current는389,144,576바이트였다. 고정 특징57,982,058,496바이트를 재사용했으며 새7B 모델 적재·backbone forward·원격 optimizer는0이다. 최초 CAL의 Torch4/3 대조 최대차9.5367431640625e-7은 사전1e-5 허용 범위였고 이 진단은 보정/GT에서 제외했다.

## 동일 원 GT 결과와 결정

원 Surface DEV32는 불량12·정상20, 원 instance bbox20개다. 같은 CAL 정상64사진의 사진별 MAX 최고값을 strict `>`로 사용하며 DEV로 cut을 선택하지 않았다. 위치는 원본 좌표·IoU0.5·최대1:1매칭이며 native200/common5를 유지했다.

| 조건 | TP/FN/FP/TN | 위치/GT | 예측 박스·정밀도 | AUROC |
|---|---|---|---|---|
| 기존 GT기여도200 | 3/9/0/20 | 2/20 | 3개·2/3 | 0.8041666667 |
| D10 확대200 | 0/12/0/20 | 0/20 | 0개·null | 0.7916666667 |

사전 기준 TP≥3·FP0·위치≥3/20·박스정밀도≥2/3을 충족하지 못했다. 기존 GT기여도200 실험 최선을 유지한다. D10 CALcut은14.98483943939209이며 정상 CAL 한 장이 DEV 불량 최고14.69085693359375보다 높았다. 이는 저장 점수의 관측이며 임계값만의 문제·Thread 인과·7B 계열 상한을 입증하지 않는다. CAL 사진 제거·cut 완화·sweep·추가 연장으로 결과를 바꾸지 않았다.

위치90%·원95% 검출/정상오탐2% 목표는 여전히 미달이다. 유형은 이 실험에서 미산출이다. 별도 Thread 정답ROI 조건부26/27·macroF1.96104를 검출부터의 유형 성능으로 합치지 않는다. 공개 반복 노출 DEV의 작은 표본이며 독립 FINAL·모집단·공장 성능이나 제품 자동 교체가 아니다.

## 최소 연결과 남은 경로

`reviewed_phase_handoff_v1.py`를 재사용한 한 호출에서 이미 닫힌 기존 GT 영수증 검증→고정 D10 변경 진단→새 ownedCPU 학습200을 실제 시작·완료했다. 이어 별도 one-shot이 새 checkpoint의864 평가→소유/정리→원 GT 채점을 자동 연결했다. 다음 예약을 기다리지 않았으며 기존 학습/평가를 데모로 반복하지 않았다. 앞단 GT는 handoff 시작 전에 이미 닫혀 있었고 평가 준비는 메인이 통합했으므로 전체 독립 planning/coding/개발 순환이나 두 ML 작업 동시 실행 완료로 표현하지 않는다.

현재 준비된 미실행 ML은 없다. 다음 성능 작업은 저장 관측과 분리된 Surface TRAIN/정상 REF의 지지 범위를 근거로 한 변경의 입력·예산·채점·중단 기준을 먼저 고정해야 한다. CAL/DEV를 TRAIN에 넣지 않으며 실패한 D10 확대를 그대로 연장하지 않는다. 이 입력/레시피 준비가 다음 계산의 병목이며 게시/UI나 이번 하드웨어 부족이 원인은 아니다. 추가 INT8/최종8·4비트 비교는 개발 완료 후다.

## 원 보고서와 메타데이터 정정

동결 scorer의 설명 필드 `positive_class_denominator`에 이전 값2,795가 남았다. 실제 train/binding/worker는5,841행·76GT·36,305행을 사용한 것이 일치한다. 이 필드는 출력 dictionary의 literal이며 모델·가중치·지도·cut·GT 지표 계산에 사용되지 않았다. 원 소스와 원 결과 bytes를 보존하고 별도 `score-metadata-corrigendum-v1.json`에서5,841로 정정했다. 추가 inference/optimizer/GT 채점은0이다.

로컬 근거는 `qa-output/surface7b-residual32-GTweight-D10-eval864-v1/Root-score-v1.json`(ece0952e…), 동일 폴더 `eval-score-chain-completion-v1.json`(b1534769…), `qa-output/surface7b-D10-controlled-decision-v1/decision-v1.json`과 정정 보충이다. 학습200·부분/과거 실패·최고 저장물·비용·노출·원 score를 보존하며 QA/runtime/특징/가중치는 Git에 게시하지 않는다.
