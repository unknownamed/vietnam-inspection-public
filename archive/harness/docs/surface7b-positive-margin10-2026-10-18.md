# Surface 7B: 양성 학습 margin 한 변경

원 정밀도 DINOv3-7B와 기존 GTweighted200을 보존하고, 같은 원 TRAIN에서 양성 loss만 바꾸는 제한 비교다. 밝기 변형 추가는 같은 노출 DEV32·원20 bbox에서 기존 최선과 같은 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3이고 AUROC는0.80417→0.79167로 낮아져 채택하지 않았다. 같은 증강·학습·평가를 반복하지 않았다.

## 새 변경을 고른 근거

별도 로컬 CPU2 진단은 두 고정 head에 같은 TRAIN 특징을 한 번 읽어 공유했다. 111그룹·50,134행·821,395,456B와 head당142호출, 총284호출·100,268 diagnostic rowviews를4.672초에 완료했다. 새 optimizer·7B·CAL/DEV 추론은0회이며 source-post·Job잔여0을 확인했다. 기존 global BCE 기록은 재사용하고 아직 없던 원/변형 TRAIN·원GT56별 고정 cut 응답만 측정했다.

기존 GTweighted200의 원 TRAIN 양성2,795행은 모두 logit0을 넘지만, 고정 CAL cut8.82055950164795를 넘은 행은1,197개(42.8%)였다. 원GT56개 중7개는 넘는 양성 행이 없고, 모든 양성 행이 넘은 GT는2개였다. 밝기 변형 학습 후 원 양성의 cut 초과는945/2,795(33.8%)로 줄었고, 넘는 행이 없는 GT7개는 그대로다. 이는 약한 bbox patch supervision의 TRAIN 응답이며 실제 결함 픽셀 GT나 DEV 위치 재현율이 아니다.

새 margin10은 기존 원 TRAIN의 bbox 밖 weak-negative14,080행 최대 logit9.297016143798828을 올림해 사전에 고정했다. 이 최대 행은 불량 TRAIN사진에서 나왔다. REF32 정상16,384행 최대값0.4726290703과 구분하며, bbox 밖 행을 semantic 정상 GT나 정상사진으로 바꾸지 않는다. CAL/DEV의 점수나 정답으로 margin 값을 선택하지 않았다.

## 사전 고정한 비교

- **양성 loss만** `softplus(10-logit)`으로 바꾸고 음성 `softplus(logit)`은 유지한다. 원33,259행(양성2,795·음성30,464), GT56별 균등 기여·class50:50·원 통계·초기화·seed·residual32·AdamW를 보존한다. 밝기 변형 행은 이번 TRAIN에 넣지 않는다.
- fresh optimizer/RNG의 새200회 run이다. 6,651,800 optimizer rowviews, 양성559,000·음성6,092,800회 노출과 checkpoint50/100/200·optimizer/RNG를 보존한다. final200만 평가하며 같은 설정 연장·다른 margin 탐색을 하지 않는다.
- 표준 unshifted TRAIN BCE와 실제 optimized margin loss를 별도로 기록한다. 같은 마지막 forward의 logits를 공유하므로 이를 위해 TRAIN을 다시 읽거나 추가 forward를 하지 않는다.
- 같은 정상 CAL64의 새 head 사진별 MAX 중 최댓값을 cut으로 삼고 strict `>`를 적용한다. margin10은 판정 cut이 아니다. 같은 노출 DEV32(불량12·정상20), 원 instance bbox20개, 기존 geometry·예측 박스 정책·IoU≥0.5·1:1 매칭을 유지한다.
- 사전 채택 gate는 TP≥3·FP0·원 bbox 매칭≥3·박스정밀도≥2/3이다. 실패하면 기존 GTweighted200을 유지한다. 원95% 검출·정상오탐2% 이하·위치 재현율/정밀도 각90% 목표와 다른 내부 개선 기준이다.

logit의 척도와 새 CAL cut도 함께 바뀔 수 있다. TRAIN의 양성 지지가 늘어도 DEV 개선을 보장하지 않으며, 조명 인과나 모델 계열의 한계를 입증하는 실험이 아니다.

## 실제 실행

새 head200은 로컬 CPU4·private Job8GiB에서31.750초에 완료했다. 원 특징544,915,456B 단일 application read, 다섯 파라미터 그룹 각200회 갱신·노출·checkpoint·source-post·Job잔여0을 확인했다. 원 backbone과 CAL/DEV 특징 재추출은0회다.

검토·동결한 유한 연결이 실제 완료200→닫힌 head 바인딩→현재 자원 입장→연구실 CPU8–11·Torch3의 같은864 평가409.454초→두 소유 정리·source-post·SSH 종료→owned CPU2 원GT 채점6.360초→gate 판단을 후속 Root 턴·예약 없이452.907초에 완료했다. 공식 head864회·별도 thread 대조1회를 구분하고, 4-vs-3 thread 최대 오차0.00000190735가 사전 허용0.00001 이내였다. 대조는 CAL cut·GT 채점에서 제외했다. 로컬 모든 Job과 연구실 소유 프로세스 잔여0이다. 지정한 유한 경로의 실행 성공이며 전체 자율 오류분석·planning/coding·다음 새ML 순환 완료를 뜻하지 않는다.

## 같은 원정답의 결과와 결정

| 노출 DEV32·원20 bbox | 보존 GTweighted200 | 양성 Margin10 |
|---|---:|---:|
| TP / FN / FP / TN | 3 / 9 / 0 / 20 | 4 / 8 / 0 / 20 |
| 원 bbox 매칭 / 20 | 2 / 20 | 1 / 20 |
| 예측 박스·정밀도 | 3 · 2/3 | 7 · 1/7 |
| 이미지 AUROC | 0.8041667 | 0.7208333 |
| 정상 CAL64 MAX cut · strict `>` | 8.82055950164795 | 20.83919906616211 |

**위치와 박스정밀도 gate 실패로 미채택**했다. 새 TP1장·기존 TP 손실0이지만, 원 GT match 추가0·손실1개다. 이미지 검출 증가로 위치 악화를 숨기지 않는다. 원 GTweighted200과 원 제품·목표·평가 계약을 유지하고 같은 margin10·200·864·GT채점의 반복·연장이나 cut sweep을 하지 않는다.

TRAIN에서도 표준 GT가중 BCE는0.006638→0.041356으로 상승했다. 양성 최소 logit은0.126→4.313으로 늘었지만 원 음성의 logit0 초과는86→444행, 최대값은9.297→33.093으로 함께 늘었다. 새 optimized margin loss0.051492는 표준 BCE와 다른 수치다. 이런 TRAIN 응답과 CAL cut 이동은 관찰이며, DEV 위치 실패의 단일 원인을 입증하거나 해당 행을 semantic 정상/결함 GT로 바꾸지 않는다. 저장된 예측7개의 별도 좌표 진단에서는 미매칭6개 중5개가 원GT 안의 작은 조각(면적비0.005958–0.050962), 1개가 모든GT 밖이었다. 기존 매칭1개 손실도 큰 박스가 작은 둘로 나뉜 사례다. 과대 범위나 여러 GT를 합친 근거는 없으며, 미검출8사진에는 positive component 자체가 없어 범위 수정만으로 모두 해결되지 않는다. 이 계산은 저장 좌표의 설명용 기하 진단이며 공식 GT 재채점이 아니다. 원 TRAIN의2,795행/43사진/56GT anchor↔GT 좌표를 원 주석과 export index로 복원할 수 있음을 확인했다. 공간 anchor 중복1,146행은 서로 다른 crop 문맥일 수 있으므로 제거하지 않는다. 다음은 기존 분류·cut·후보를 고정하고 TRAIN 원GT를 이용하는 범위 회귀의 target/encoding·추론·유한 예산 검토이며 새 학습은 아직 준비 중이다.

이번 실행 전 빈 stdout 때문에 원 실패 영수증을 잃을 수 있는 복제 경로를 발견했다. 검토된 own-QA `*-stdout.json`에만 빈 파일 핀을 허용하는 좁은 수정을 적용하고, 절대/상대경로 정규화와 실제 종료200 바인딩 조건을 유지했다. 기존 모든 소스·실패·비용을 보존하며 재학습·무원인 재시도나 일반 복구 플랫폼을 만들지 않았다.

원 GT·분할·TRAIN/REF/CAL/DEV 노출·최고 저장물·기존 R18/Casting/Thread 제품은 보존한다. 위치·유형·공장 자격을 이미지 호성적으로 대신하지 않는다. 평가 사진 구성은 공유v3 그대로여서 ZIP 재업로드0이며 추가 양자화·최종 배포 비교는 개발 완료 후다. 원 영수증은 로컬 `qa-output/surface7b-photometric70-TRAIN-fixedcut-response-v1/`, `qa-output/surface7b-residual32-GTweight-positiveMargin10-local-head-v1/`, `qa-output/surface7b-residual32-GTweight-positiveMargin10-eval864-v1/`, `qa-output/surface7b-positiveMargin10-minimal-handoff-v1/`에 보존하고 Git에는 올리지 않는다.
