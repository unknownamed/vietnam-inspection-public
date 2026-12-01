# Surface 7B: 고정 후보의 원 정답 기반 박스 회귀

기존 GTweighted200 분류 head·통계·CAL cut·후보 3개·사진별 점수와 판정을 고정하고, 연결 성분의 좌표 범위만 TRAIN 원 bbox를 감독한 회귀 좌표로 바꾼 제한 비교다. 중심 이동과 크기 변경을 허용하며 단순히 기존 박스를 확대하는 규칙과 구분한다. 결과는 위치와 박스정밀도 악화로 **미채택**했다. 기존 최선과 제품을 유지한다.

## 결과 전에 고정한 한 변경

원 TRAIN43사진·bbox56개에서 원 crop55개의 양성2,795행만 썼다. 고유 사진/공간 anchor는1,649개이고 서로 다른 crop 문맥의 중복1,146행을 보존했다. 원 overlap GT 배정과 GT별 균등 기여를 유지했으며 정상·REF·CAL·DEV 행은 회귀 학습에 넣지 않았다. GT는 원 instance bbox이고 semantic mask나 작업자 ROI로 바꾸지 않았다.

고정7B의 기존4,096차원 특징과 원 통계에 새 Linear4096→4(16,388파라미터·weight/bias 두 tensor)를 붙였다. zero-init·seed20261017·GT균형 SmoothL1 beta1·좌표4축 평균·fresh AdamW(lr0.001/wd0.01) 200회, 총559,000 optimizer rowviews를 사전 고정했다. 원 학습의 중단점 재개가 아니다. checkpoint50/100/200과 optimizer·CPU RNG를 보존하고 final200만 평가했다.

표현은 실제 native patch 중심에 대한 GT중심 offset/1024 및 log(width/1024), log(height/1024)다. 추론은 이미지 경계로 중심과 모서리를 clip하고 폭·높이의 사전 유한 범위를 적용한다. 원 tile 원점820 등과 local patch index를 그대로 사용하며 native좌표를16으로 나눈 값으로 역산하지 않는다. rounding·추가 NMS·후보 삭제/추가·GT 기반 fallback은 없다. 비정상 출력은 전체 실패로 보존한다.

같은 CAL64 MAX cut8.82055950164795·strict `>`·노출 DEV32(불량12/정상20)와 원 instance20개를 유지했다. 후보마다 저장된 최대 logit patch 한 행을 선택하고 동률은 tile/index 순서로 고정했다. 원GT를 사용해 peak를 선택하지 않았다. 원 후보 수가3개이므로 최대 위치 검출도3/20이며 원90% 위치 목표를 달성할 수 있는 전체 검출 실험이 아니다. 사전 개선 gate는 TP≥3·FP0·원GT 매칭≥3·박스정밀도≥2/3이다.

## 실제 실행과 수신 오류 수정

준비된 학습은 후속 수신·채점 구현이나 게시/UI를 기다리지 않고 로컬 CPU4·private Job8GiB에서 실제200회를7.953초에 마쳤다. 시작 가용 RAM은42,402,664,448B였고, 원 특징45,793,280B만 읽었다. 두 파라미터의 optimizer step각200·nonzero gradient·checkpoint·source-post·Job잔여0을 확인했다. 마지막 TRAIN 좌표 MAE는 정규화된 offset X/Y 약0.00920/0.00814·log크기 약0.07708/0.08089다. 이는 TRAIN fitting이며 DEV 위치 성능이 아니다.

첫 원격 reader는0B를 읽은 채 실패했다. 별도0payload probe에서 SSH가 이미 PID=PGID=SID인 독립 세션으로 시작한 상황에 `setsid()`를 다시 호출해 EPERM(errno1)이 난 것을 확인했다. 당시 원 파일3개의 FD8과 mode는 일치했고 host RAM약88.24GB·memory/CPU/IO PSI0이어서 자원 부족의 근거가 없었다. 첫 실패의 cleanup=false와 0B part를 그대로 보존했고, 후속 bootstrap 두 소유 정리 증거를 별도로 남겼다.

새 reader v2는 PID=PGID=SID·PGID/SID멤버가 자기 자신 하나임을 검증한 경우에만 기존 독립 세션을 사용한다. 그 외에는 새 세션 생성 후 동일 조건을 검증한다. 타인 프로세스·공유 그룹을 수용하거나 종료하지 않았다. 원 자원·IO 보호와 FD8·두 정리·source-post를 유지하고 원 오류와 cleanup 오류의 보존을 분리했다. 남은 원 특징3행 합49,152B만1.528초에 받았고 각 행의 신선 SHA를 확인했다. 과거 전체 특징 SHA와 현재 부분 읽기 SHA를 구분하며 전체파일을 다시 해시했다고 주장하지 않는다. SSH 종료와 각 reader 두 잔여0 확인을 마쳤다.

owned CPU2·private8GiB에서 받은3행을 한 batch로1회 회귀하고 원 IoU≥0.5·1:1 GT 채점을2.140초에 마쳤다. 기존864 classification지도·7B·분류 추론과 학습을 반복하지 않았다. worker는1.766초이며 Job잔여0·source-post를 확인했다. 이번 수신 오류는 메인이 조정했고 전체 학습→수신→채점이 무인 자동 전환됐다고 주장하지 않는다. 이전에 검증한 유한 자동 연결의 영수증도 보존한다.

## 같은 사진·원20GT의 결과

| 노출 DEV32·원20 bbox | 기존 성분 범위 | 새 anchor bbox 회귀 |
|---|---:|---:|
| TP / FN / FP / TN | 3 / 9 / 0 / 20 | 3 / 9 / 0 / 20 |
| 원 GT 매칭 / 20 | 2 / 20 | 1 / 20 |
| 예측 박스·정밀도 | 3 · 2/3 | 3 · 1/3 |
| 이미지 AUROC | 0.8041667 | 0.8041667 |
| CAL64 cut·strict `>` | 8.82055950164795 | 8.82055950164795 |

분류와 후보 수는 그대로지만 위치가 악화해 gate를 통과하지 못했다. 같은 encoding/loss/head200 연장·재학습·3행 추론·GT 재채점·threshold sweep은 하지 않는다. 원 GTweighted200의 위치2/20·박스정밀도2/3과 모든 실패·비용·노출을 보존한다. 제한된 회귀의 TRAIN fitting으로 모델 계열의 상한이나 현장 성능을 단정하지 않는다.

유형은 이 자료에서 검증하지 않았으며 원95% 검출·정상오탐2%·위치재현율/정밀도90% 목표를 낮추지 않았다. Casting A512/API14·Thread 조건부 유형 API3·R18와 이전 제품은 변경하지 않았다. 공유v3 사진 구성은 그대로여서 ZIP 업로드0이고 추가 양자화·최종 배포 비교는 개발 완료 후다. 원 영수증은 로컬 `qa-output/surface7b-GTweighted200-anchor-bbox-regression-v1/`에 보존하며 Git에 올리지 않는다.
