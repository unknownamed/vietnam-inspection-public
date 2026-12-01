# Surface 정상 TRAIN 사진 32장 추가 비교 · 2026-10-18

정상 사진 범위를 넓힌 제한 비교는 미채택했다. 같은 노출 DEV32(불량12·정상20)에서 TP4/FN8/FP1/TN19, 원20 instance bbox 중2매칭·예측7·정밀도2/7이었다. 기존 GTweighted200의 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3을 유지한다. 원95% 검출·정상오탐2% 이하·위치재현율/박스정밀도90% 목표는 미달이다.

## 결과 전에 고정한 한 변경

원 Surface TRAIN 양성43사진/56GT·양성2,795행과 기존 음성30,464행, 통계·초기화·seed·GT 균등 가중·class50:50 BCE·fresh AdamW200을 보존했다. 기존 정상참조32에 원 TRAIN 정상32사진의 음성16,384행만 추가했다. 총49,643행(양성2,795·음성46,848)이며 원 양성·정상 역할을 바꾸지 않았다.

실제 TRAIN 정상499·불량43과 전체 DEV·REF·CAL·기존 입력을 대조했다. 제외 후 적격 정상403장 중32장을 모델 출력 확인 전에 고정했다. 새32장과 제외 집합 사이 원사진·decoded RGB exact 중복은0이다. 근접 중복·촬영 세션 독립성을 입증한 것은 아니다. 과거 R18/D-FINE의 `previously_fitted_train` 노출도 보존하며 미사용 사진이라고 표현하지 않는다.

원본2448×2048·9 native1024 타일·원32사진과 같은 reference-alias512행 선택 규칙을 유지했다. REF의 사진당512행 MAX와 CAL의36,864행 MAX 차이는 극값 표본 수가72배 다른 진단이다. 정상 사진 범위 부족의 확정 인과로 쓰지 않았다. REF/CAL/DEV를 새 학습 사진으로 편입하지 않았다.

## 실제 실행과 최소 경로 수정

| 단계 | 실제 자원·계산 | 시간 |
|---|---|---:|
| 새 TRAIN 정상32 특징 | 연구실 GPU3·CPU8–11·private40GiB, 새288 forward, 기존 특징 재계산0 | worker505.742초 / 부모647.250초 |
| compact 수신 | 검증된32파일·268,435,456B, FD/SHA 검증 | 부모 시간에 포함 |
| 새 head | 로컬 CPU4·private8GiB, 실제200갱신·9,928,600 optimizer rowviews | 44.610초 |
| 같은 평가 | 연구실 CPU8–11·Torch3·private12GiB, 공식864지도+별도 thread진단1 | 409.359초 |
| 같은 원 GT 채점 | owned 로컬 CPU2, 원20bbox·IoU0.5·1:1 | 6.672초 |

GPU 최대 allocated13,752,419,840B·reserved14,082,375,680B다. 정상 계산 wall 한도는 없었다. 각 연구실 실행의 두 소유/정리·source-post·SSH 종료, 로컬 Job잔여0을 확인했다. 특징 추출과 평가는 optimizer0이며 실제 학습은 head200뿐이다. 원본7B는 갱신하지 않았다.

head는5개 parameter의 실제 step200과 checkpoint50/100/200·optimizer/RNG를 보존했다. 양성 rowviews559,000은 같고 음성 rowviews는9,369,600으로 증가했다. 원대조군 대비 총 노출3,276,800 증가가 있으므로 동일 계산량 비교라고 주장하지 않는다. application feature read는813,350,912B였다.

첫 유한 실행기는 GPU 종료·수신→입력 결속→CPU200을 실제 자동 연결했다. 평가 직전 기존 기준 점수 `ac05f5f8…`가 static 허용 목록에 빠져 metadata 단계에서 종료됐다. 학습·자원 실패가 아니며 원 실패/비용/소스를 보존했다. 추가 adapter의 `save` alias 누락도 실행 전에 발견해 미실행v1을 보존하고 새v2에서만 보완했다.

새 평가 전용 실행기는 기존 closed200·실제 binding을 그대로 받아 누락된 기준 점수 핀만 보충했다. 새 GPU·물질화·학습·binding 호출0으로 현재 자원 입장→864평가→두 소유정리/source-post/SSH→owned GT채점→고정 gate를 다음 예약이나 메인 재호출 없이 완료했다. 첫 실패까지 포함한 전체 경로가 무중단이었다거나 전체 독립 planning/coding/새ML 개발순환이 완성됐다고 표현하지 않는다.

## 동일 평가 결과와 결정

CAL64 사진별 MAX의 최댓값6.706663608551025를 strict `>`로 사용했다. DEV로 컷을 고르거나 sweep하지 않았다. 원 CAL64/DEV32/원20bbox·geometry·채점 계약을 보존했다.

| 범위 | 기존 GTweighted200 | 정상32 추가 |
|---|---:|---:|
| TP / FN / FP / TN | 3 / 9 / 0 / 20 | 4 / 8 / 1 / 19 |
| 불량 사진 검출 | 3/12 | 4/12 |
| 정상 사진 오탐 | 0/20 | 1/20 |
| 원 instance 위치 | 2/20 | 2/20 |
| 예측 / 박스 정밀도 | 3 / 2/3 | 7 / 2/7 |
| 이미지 AUROC | 0.8041666667 | 0.7708333333 |

사전 gate TP≥3·FP0·위치≥3/20·정밀도≥2/3 중 FP·위치·정밀도가 실패했다. 같은 정상32/288/head200/864/GT를 반복하거나 같은 설정을 연장·컷 탐색하지 않는다. 기존 best/config·제품·정답·노출·원 실패를 유지하고 다음 원인은 저장된 변경 출력으로 분석한다. 미지원 유형/확률은 null이며 작은 노출 DEV의 결과를 독립 FINAL·모집단·공장 성능으로 확대하지 않는다.

## 내부 실행 근거

실행 산출물은 로컬 QA/runtime에만 보존하며 GitHub·공개 평가 ZIP에는 올리지 않는다.

- 최종 `Root-controlled-completion-v1.json`: `c5652f36094ba673eaab1451668e69b22bc88d2a4911ba5e9610efb6df74293b`
- 원 GT score: `2111894bce113ca1ccd5cc8ec2b8c6e83a17621e89892b0eb9dcde8b651969ab`
- gate: `d490124cab3ff6234b59ee5041f09ff81767ca8ae79c76374fee2b92e0d6ed5a`
- 새 head200: `9422d902459e30235703ab94e6360a38abaa8500fb2c746219b57110833f05f0`
- 원 첫 실패 부모: `c13ca77d74031288ea1c46e02f919af24044637ebb1bbba1d802599f3769bc78`

사진·GT·평가 구성 변경0이므로 공유v3의389사진·논리11ZIP은 재업로드하지 않는다. 추가 INT8 수정·8/4비트 최종 비교는 개발 완료 후다. [현재 구현 상태](implementation-status.md), [기존 회귀 비교](surface7b-anchor-bbox-regression-2026-10-18.md)를 함께 따른다.
