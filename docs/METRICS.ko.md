# 하네스·모델의 보존된 실측

### 실측 성능과 학습 추이

![보존된 개발 평가 성능](charts/performance.png)

![실제 TRAIN 학습 손실](charts/training-progress.png)


아래는 기존에 노출된 개발 평가 결과를 재사용한 기록이다. 현재 상주 프로세스의 모델/head/정책 바이트를 다시 확인한 성능 인증이 아니며, 학습 중 최고값을 현재 제품 성능으로 자동 승격하지 않는다. 새 학습·추론·GT 채점은 하지 않았다. DEMO009는 준비된 시연 예시이며 실제 모델 성능 시험을 대신하지 않는다. 현재 Thread 추가 상주는 보류하며 기존 저장 결과/보고서를 재사용한다. Casting은 보존된 기존 이미지 판정 경로의 성과로, 009 DEMO나 현재 상주 선택 기능으로 확대하지 않는다.

| 구성·평가 범위 | 불량 검출 | 정상 오탐 | 원 instance 위치재현율 / 박스정밀도 | 유형 macro F1 |
|---|---:|---:|---:|---:|
| Surface GTweighted200 · DEV32 (불량12/정상20) | 3/12 (25%) | 0/20 (0%) | 2/20 (10%) / 2/3 (66.67%) | 미측정 |
| Thread T7 · 정답 ROI27/불량사진14 | 해당 없음 | 해당 없음 | 해당 없음 | 0.961039 · 정답 ROI 조건부 (26/27) |
| Team AMF · 직접 원판정 1,056장 | 306/477 (64.15%) | 20/579 (3.45%) | 미측정 / 미측정 | 미측정 |
| Team ANMF · 직접 원판정 983장 | 145/447 (32.44%) | 3/536 (0.56%) | 미측정 / 미측정 | 미측정 |
| Casting A512/head200 · DEV160 (불량80/정상80) | 80/80 (100%) | 0/80 (0%) | 위치 GT 없음 / 위치 GT 없음 | 유형 GT 없음 |


위치 수치는 원 instance GT에 IoU≥0.5, 일대일 매칭을 적용한 값이다. semantic mask IoU와 다르다. Team의 보존된 불량 mask 평균 IoU는 AMF 0.153385/ANMF 0.076746이지만 이를 instance recall/box precision으로 바꾸지 않는다. Thread F1은 정답 ROI를 먼저 제공한 두 지원 유형(원 GT support10/17)의 조건부 결과다. 검출부터의 종단 유형 성능이나 정상 판별 성능이 아니다. Casting DEV160은 기존 DEV32(16/16)+추가 DEV128(64/64)이며 기존32를 다시 더하지 않는다.

## 원판정과 과거 반올림 보고

Team 직접 평가는 같은 원 분할의 AMF1,056+ANMF983=2,039장으로, 원 2,497장 비교의 부분집합이다. 둘을 합산하지 않는다. 기존 head/cut을 유지한 raw ANMF는145/447이며 notebook식 `round(score,4)>head_thr` 보고에서는138/447(30.87%)이다. 7건 차이를 숨기거나 두 값을 혼합하지 않는다. AMF 직접 raw와반올림은306/477로 같고 과거 원 보고만307/477(64.36%)이다. 정상 오탐 분모/건수는 동일하다. 2,497장은 MPDD6종+AMF/ANMF의 과거 비교이며 팀원 열 일부는 원 보고 재사용으로, 전체 엔진의 새2,497회 실행이 아니다. 우리7B 정상참조 비교는 AMF59/477·FP15/579, ANMF15/447·FP1/536이며 팀원의 품목별 학습 head와 학습조건이 다르다.

## 별도 실험과 목표

등록 Thread 조건부 경로와 별도로 보존한 native-context 실험은 같은 DEV32(불량14/정상18)에서TP14/FN0/FP2/TN16, 위치6/27, 박스정밀도6/63, 종단 유형F1 null이다. 이 값을 현재 조건부 제품이나 Surface의 성과로 바꾸지 않는다. 목표는 검출≥95%, 정상오탐≤2%, 원instance 위치재현율·박스정밀도 각각≥90%, 지원 유형 macroF1≥0.90이다. 목표와 실측을 분리하며 이 다섯 목표의 통합 달성·전 품목/공장 자격은 입증되지 않았다. 정상20장에서FP0이라는 작은 표본은 모집단 오탐≤2% 인증이 아니다.

## 학습 추이의 범위

[`data/series.json`](data/series.json)은 Surface GTweighted residual32와 Casting A512의 서로 다른 TRAIN 학습200단계 손실을 각각 모두 보존한다. Surface는43양성사진/56GT·양성2795행+음성30464행, 총6,651,800 optimizer 행노출이다. Casting은TRAIN512(256/256), 총102,400 사진노출이다. backbone은 고정이며 최종 checkpoint는각200이다. 손실 감소는 DEV 검출 성능 향상이 아니며, 중간checkpoint의동일GT 성능곡선은 미측정이다. 서로 다른run의loss를하나로잇거나보간하지 않는다. 그래프는 기존 기록을 설명하며 미사용FINAL을 주장하지 않는다.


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
