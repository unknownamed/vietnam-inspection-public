# REF 정상 꼬리 보강 · 실제 비교와 미채택

2026-10-18, 현재 residual head가 놓친 원 REF 정상행을 추가한 fresh200을 같은 CAL64·DEV32·원20 instance bbox로 평가했다. **TP2/FN10/FP0/TN20·위치1/20·예측4·박스정밀도1/4, AUROC0.8**로 사전 기준에 미달했다. 기존 GTweighted200의 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3·AUROC0.8041667을 유지한다. 새 후보를 채택하거나 제품·cut·정책을 교체하지 않으며, 같은 설정의 학습 연장·추가 mining·864 재평가·cut sweep을 하지 않는다.

## 원 실패와 봉인된 부분 결과

앞선 mining v1은 CPU PSI some21.22>20으로31.516초, CPU9 guardian/CPU8 worker·Torch1로 분리한 v2는 IO full1.23>1로33.547초에 우리 작업부터 보호 중단했다. 원 실패·비용·부분 결과를 보존했다. v2의 봉인28장은196 head calls·100,352 rowviews·선택 특징234,881,024B의 완료 하한이다. 실패한 전체 시도의 실제 총 호출수나 읽기량은 미확정이다.

후속 tail4는 원28장의 모델 계산을 반복하지 않고 마지막4장만 실제28 head calls·14,336 rowviews로 완료했다. worker12.339초 뒤 guardian의 종료 조건인 최소 quiet window3개에 실제2개가 미달해 원 parent는 exit1·`failed_cost_retained_not_performance_zero`로 닫혔다. 두 번의 소유부재·source-post·SSH 종료는 확인했지만 guardian terminal success/final-poll freshness는 false다. 원 실패를 성공 영수증으로 바꾸지 않았다.

별도 CPU 메타데이터 보충 검증은 닫힌 worker 결과·4장 체크포인트·원 logit·두 empty cleanup audit를 검증해 원28장과 결합했다. 이 보충 검증의 새 모델 호출·SSH는0이며 guardian 성공을 주장하지 않는다. 합쳐진32장의 선택은 사진당512행·총16,384행이고 사전 novel 정의를 만족한 행은7개다. 7개를 새 사진 수나 불량 수로 해석하지 않는다. 원 bank의 역사 전체 SHA와 같은 FD 식별값·사진별 SHA에 근거한 자격을 유지하며 새 전체 bank SHA를 계산했다고 쓰지 않는다.

## compact 전송과 한 변경 학습

실제 보호 전송은 old28 prefix234,881,024B와 new4 tail33,554,432B만 연결해 **268,435,456B(256MiB)**를 받았다. 32개8MiB range마다 원 inode·SHA·현재 Linux FD8 before/after·소유 UID/cwd/PID/start/PGID/cgroup를 확인했고 로컬 Windows 식별값·결합 SHA를 검증했다. 원2GiB bank 전송은0B다. 특징 SHA는 `0b44225135aed5c4de8388dd75f1205b3e92afda7ffa2da1ac6d59fae64bd84f`다. 과거 compact FD8이 없었던 사실과 원 전송 준비 실패도 보존했다. 새 v3가 원3pin과 부가 remote_path 필드를 구분해 실제 전송을 닫았고, 이전 v2의 preclaim 실패는 SSH0으로 보존했다.

원 TRAIN43사진/56GT와 REF32의 기존 선별을 포함한33,259행(양성2,795·음성30,464)을 보존하고 원 REF의 고유 정상16,384행만 추가했다. 기존33,259행은 TRAIN bbox 양성2,795·선택 음성14,080과 REF32의 기존 선택16,384행으로 구성된다. 추가는 같은 REF 사진의 다른 행이며 새 사진16,384장이 아니다. 총49,643행·음성46,848행이다. 원 통계·GT 균등 양성 가중·class-balanced BCE·residual32 구조·seed를 유지했고 대조군은 재학습하지 않았다. CAL/DEV를 mining 선택이나 학습에 넣지 않았다. 새 optimizer/RNG의 fresh200이며 이전 run 재개가 아니다.

로컬 CPU4/전용 Job8GiB에서 실제200 update·**9,928,600 optimization rowviews**를 parent43.750초에 완료했다. 이 노출량은 초기화 확인용 TRAIN 진단 노출과 구분한다. 새7B 적재·backbone forward·CUDA는0이다. 50/100/200 저장물과 optimizer/RNG·실패·비용·노출을 보존하며 최종200만 평가했다. 최종 checkpoint SHA는 `fcd0d07ac13d17dfc37146fc770708c3f1c20b647acf452999325fa675349167`(1,671,454B)이다. 8GiB는 Job 제한이며 측정 peak RAM이 아니다.

## 같은 평가와 사전 gate

연구실 CPU8–11/Torch3에서 보존 특징의 CAL576+DEV288=864 tile을 새 head로 평가했다. 진단용 reference head1회는 CALcut·GT 채점에서 제외했다. parent431.468초·exit0이며 새7B 모델 적재·backbone forward·remote optimizer update는0이다. 두 번의 소유부재·source-post·SSH 종료 뒤 로컬 owned CPU2 원GT 채점6.672초를 완료했다.

정상 CAL64의 최종 head MAX **9.381342887878418**에 strict `>`를 적용했다. DEV로 cut이나 checkpoint를 선택하지 않았다. 같은 노출 DEV32(불량12/정상20)·원20bbox·IoU≥0.5·최대1:1 매칭에서 native200/common5가 모두 아래와 같다.

| 항목 | 보존 GTweighted200 | REF 정상행 보강 fresh200 |
|---|---:|---:|
| TP / FN / FP / TN | 3 / 9 / 0 / 20 | 2 / 10 / 0 / 20 |
| 원GT 위치 일치 / 20 | 2 / 20 | 1 / 20 |
| 예측 박스 수 | 3 | 4 |
| 박스정밀도 | 2 / 3 | 1 / 4 |
| AUROC | 0.8041667 | 0.8 |

사전 gate는 TP≥3·FN≤9·FP0·원GT 위치 일치≥3·native 정밀도≥2/3다. 정상 오탐0만 유지했고 TP·위치·정밀도 기준은 실패했다. 보존 최선도 원95%/2%·위치90%/90% 목표에는 미달한다. 원GT·역할/분할·노출·목표를 낮추지 않는다. 이 결과는 관련 공개 개발 사진의 제한 비교이며 정상 모집단 FPR·촬영/세션 독립·M&C 공장·전체 제품군 자격이 아니다.

닫힌 두 점수만 비교한 후속 진단은 같은32장·원GT 일치를 확인했고0.002초·새ML0으로 완료했다. 각 고정 CALcut 대비 정상 DEV의 최대 signed margin은−2.62076→−4.67027로 낮아졌지만 불량 중앙 margin은−2.35928→−5.38637로 악화됐고 기존 TP1장을 잃고 새 TP는 얻지 못했다. cut은8.8205595→9.3813429였으나 이것만으로 임계값 변화가 단독 원인이라고 확정하지 않고 cut을 조정하지 않는다. 현재 미실행 준비 ML은 없으며 다음 한 원인 변경은 저장 결과에 근거한 새 사전 고정 레시피가 필요하다. 다음 레시피 검토는 하드웨어·UI·게시 완료를 기다리지 않는다.

## 실제 자동 연결 범위

동결한 유한 연결에서 **fresh200 학습→닫힌 최종 checkpoint 바인딩→평가 준비→같은864+진단1→두 정리→owned 원GT 채점→고정 gate 판단**이 Root 후속 턴이나 heartbeat 없이 이어졌다. 전체488.140초·exit0·로컬 Job잔여0·source-post를 확인했다. 모델 성능 개선과 별개로 이 지정 경로의 실제 연속 실행은 완료했다.

이 연결은 사전에 검토한 한 실험의 유한 실행이다. 새로운 오류 원인의 자율 분석→planning/coding→다음 새 ML까지 이어지는 독립 개발 전체 순환은 아직 입증하지 않았다. 이번 gate 실패 뒤 추가 모델 계산을 자동 승인하지 않는다.

## 보존 근거

아래 영수증과 동결 원장은 비공개 QA에 보존하며 게시 대상은 이 결과 설명뿐이다. 원본 데이터·특징·checkpoint·환경·QA payload는 업로드하지 않는다. 공개 문서만으로 독립 재현 가능한 묶음이라고 주장하지 않는다.

| 원 영수증 | SHA256 | 바이트 |
|---|---|---:|
| combined32 worker supplement | `c90155c3fa6872885476d9665c734089d148d6648d8dc6438d5eb07708fa34f7` | 2624012 |
| 실제 compact 전송 | `4af6d76caa679b6c7c541a7d5d098d4103fb548b26c98629a2bfbc27093cc286` | 118612 |
| owned fresh200 완료 | `acf44e84347d8e7c1a2ed1af38622077e9ef972b648e7aec7b60142d9ce95c07` | 1841 |
| 실제864 평가 parent | `e9ab1a1d2cadb0c2032cea5d6f601be35f39031bf200e6b4dba6d5c694393ae9` | 473338 |
| 원GT score | `ac29a334be71ac6296f671b34c9eeb25f58eaa3320f8b400fb56c91e10bf4a17` | 163841 |
| gate 판단 | `9c0f86b79acfd29b265350ce33700b0a515ad33737efe312524d596bbbad8894` | 2211 |
| owned 유한 연결 완료 | `5dc9119835a9ab272a8e5f1317d100160c26257a779e2e24c34dc4439915a07a` | 1513 |
| 연결 결과 | `560df629e1a36605a4800d08e3915bf9b38d3863ada423f312c914f380305c54` | 1201 |
| Root 최종 통제실험 결론 | `602dfb5604a7dfdbbdbd1955e801b241c0bede280c8bea18516c93646e1503c4` | 3054 |
| 저장 점수 쌍 진단 | `d7e74076bcecab5f4fbdfe1cd703c2e38032b49f62286d2c6b2639287f857c79` | 14704 |

Casting A512 API12/13·R18·Thread 조건부 유형 API3와 최근50건 이력 복원은 그대로다. 사진 ZIP의 구성도 바뀌지 않아 재업로드하지 않는다. 추가 INT8 수정·최종8/4비트 비교·로컬 배포 판단은 개발 완료 후 순서를 유지한다. [원 위치 응답 진단과 실패 이력](selected7b-position-response-diagnostic-2026-10-18.md), [Thread 실제 제품·이력 범위](thread-context25-owned-api-2026-10-18.md).
