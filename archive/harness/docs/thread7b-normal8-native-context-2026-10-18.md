# Thread normal8 실제 비교와 native 문맥 후속

normal8은 같은 노출 Thread DEV32(불량14/정상18)·원27 instance GT에서 비교했다. 정답ROI를 제공한 기존26/27·macro F1 .961039는 별도 조건이다. 원목표·Surface best·제품은 변경하지 않았다.

| head | TP/FN/FP/TN | 원GT 위치/예측수 | 박스정밀도 |
|---|---|---|---|
| 기존 D10 | 14/0/18/0 | 6/27·533 | 6/533 (1.1257%) |
| normal8 | 11/3/0/18 | 4/27·34 | 4/34 (11.7647%) |

[실제 normal8 채점](../qa-output/thread7b-D10-normal8-query-score-v1/Root-score-v1.json)의 CAL64 고정cut은14.248302459716797 strict>다. TP−3·위치−2·FP−18과 정밀도 상승의 트레이드오프다. 사전gate(TP≥14·FP≤11·위치≥6·정밀도≥6/533)는 false로 미채택이며 동일 설정 연장·cut sweep은 없다. 기존 D10 Surface 검출0/12·위치0 실패도 보존한다.

34개 모두 유형을 출력했지만 원GT27 전체 종단 macro F1은 .1212121212다. 유형별 원GT support10/17에서 클래스0 TP0/FP18/FN10, 클래스1 TP4/FP12/FN13이다. geometry 매칭 typed support는 [0,4]여서 조건부 macro F1은 null이다. 매칭된4/4만으로 전체 유형 성능을 주장하지 않는다.

[정상TRAIN8 특징72→CPU4 fresh200](../qa-output/thread7b-D10-normal8-CPU200-v1/Root-closed72-to-training200-reconciliation-v1.json)은 완료했다. 음성4096행 추가로 negative34560행·기존 positive5841·원GT76·원stats를 유지했고 기존 D10보다 음성 행 노출819,200회가 늘어 계산량 일치 비교는 아니다. 원CAL576 기록을 재사용했다. 실제query는 GPU3/CPU0–3에서 검출288+유형34=322forward·optimizer0·부모786.078초이며 두 runtime/정리·source-post·SSH종료를 확인했다. [Owned CPU2 동일GT](../qa-output/thread7b-D10-normal8-query-score-v1/owned-CPU-score-completion-v1.json)는2.844초·exit0·Job0·source-post true다. [같은 호출 query→정리→GT](../qa-output/thread7b-D10-normal8-query-native32-v1/finite-query-to-GT-completion-v1.json)는 실제 완료했지만 전체 자율 개발순환 완료는 아니다.

## native 문맥: 학습·같은GT 평가·저장진단 완료

모델 출력 전에 원Thread TRAIN10/GT20의 native격자 양성47tile·5006행을 metadata로 고정했다. 원본 crop·GT·평가분할을 변경하지 않고 모델에 제공하는 양성 문맥만 바꾼 후속이다. [실제47특징 추출](../qa-output/thread7b-native-TRAIN-positive-feature47-v1/00000000-0000-4000-8000-3a8cf3086061.json)은 GPU2/CPU8–11에서182.593초·82,018,304바이트·optimizer0·두 정리/source-post/SSH종료로 완료했다. 이전 GPU3 평가와의 동시 추론 중첩은 입증하지 않았다.

[CPU4 fresh200 전체 연결](../qa-output/thread7b-native-TRAIN-context-CPU200-v1/feature-to-training-completion-v1.json)은39.468초에 닫혔다. 원Surface 양성2795행/GT56·음성34560행을 유지하고 Thread crop3046행을 native5006행으로 교체해 양성7801행·원GT76·전체 rowviews8,472,200이다. 기존보다 양성 노출392,000회 증가로 계산량 일치 비교가 아니다. [닫힌 head binding](../qa-output/thread7b-native-TRAIN-context-CPU200-v1/head-binding-v1.json)의 checkpoint SHA는 `a6334a6c`로 시작한다.

[native-context 실제 원GT 결과](../qa-output/thread7b-native-context-head-evaluation-v1/score/Root-score-v1.json)는 같은Thread32(불량14/정상18)·원27GT에서 TP14/FN0/FP2/TN16이다. native63예측·truncation0에서 위치6/27(22.222%)·정밀도6/63(9.5238%)다. 주대조 normal8의11/3/0/18·위치4/27·예측34·정밀도4/34보다 TP+3·위치+2이지만 FP+2와 박스정밀도 악화를 함께 보존한다. 보조 D10의14/0/18/0·위치6/27·예측533보다 FP·정밀도는 개선했지만 주대조를 바꾸지 않는다. 사전 실험gate(TP≥14·FP≤11·위치≥6·정밀도≥6/533)는 true다. 원목표95%/정상오탐≤2%·위치/정밀도90%·유형F1 .90은 충족하지 못했고 Surface best·normal8·A512·R18 제품 자동교체는 없다. [실험gate 통과 후보 설정](../configs/comparison/thread7b-native-context-candidate-v1.json)으로 별도 보존한다.

common5에서는 매칭6/예측52·잘림11로 유형52/63·미분류11이며 종단 macro F1은 null이다. 매칭된 typed support [0,6]이므로 조건부 macro F1도 null이고 6/6을 전체F1로 쓰지 않는다. 실제 검출288+유형52=340encoder·optimizer0·query 부모806.156초, 원CAL576은261.593초·cut14.381462097167969 strict>로 닫혔다. 두 runtime/소유 정리·source-post·SSH종료 뒤 동일GT CPU2 3.172초를 잇는 [전체 CAL→query→GT](../qa-output/thread7b-native-context-head-evaluation-v1/loop-completion-v1.json)는1,080.828초에 실제 완료했다. 전체 자율 개발순환 완료는 아니다.

[저장 결과 진단](../qa-output/thread7b-native-context-postscore-diagnosis-v1/diagnosis-result-v1.json)도 새모델·GT matching0으로 완료했다. 원GT27 중 성공6, 미매칭21은 후보와 교차0인8개와 교차하지만 IoU<.5인13개다. 클래스0 GT10은 모두 미검출이고 매칭6은 클래스1이다. 진단 child wall은0.015초이며 [owned 진단 연결](../qa-output/thread7b-native-context-postscore-diagnosis-v1/owned-diagnostic-completion-v1.json)의552.078초는 대기 포함으로 진단 계산시간이 아니다. exit0·Job0·source-post를 확인했고 학습 원인은 확정하지 않았다.

Thread CAL37은 [실제333forward](../qa-output/thread7b-native-context-ThreadCAL37-v1/00000000-0000-4000-8000-f5b8ba42424c.json)를 GPU2/CPU4–7/Torch4에서841.453초·optimizer/유형/DEV0으로 완료했다. 두 runtime/소유 정리·source-post·SSH종료를 확인했고 [CAL37 MAX binding](../qa-output/thread7b-native-context-ThreadCAL37-v1/cal-binding-v1.json)의 cut16.259315490722656 strict>를 고정했다. [같은 저장 DEV32/원27GT CPU 채점](../qa-output/thread7b-ThreadCAL37-savedDEV32-score-v1/Root-score-v1.json)은 TP12/FN2/FP1/TN17·위치3/27·예측48·정밀도3/48(6.25%)이며 common5는3매칭/42예측이다. 기존 native후보14/0/2/16·위치6/27·예측63·정밀도6/63 대비 TP−2·위치−3·FP−1·정밀도 악화다. 유형은 원예측과 exact 일치한2개만 재사용하고46개는 미분류여서 종단 F1은 null이다. gate false로 미채택하며 기존 native 실험후보·normal8·Surface best·제품을 유지한다.

동일288개 지도를 각1회·총23,168,848바이트 읽어 geometry를 다시 봉인한 뒤 GT를 연결했고 추가모델·head·유형·optimizer·SSH는0이다. [Owned CPU2 채점](../qa-output/thread7b-ThreadCAL37-savedDEV32-score-v1/owned-CPU-score-completion-v1.json)은1.015초·exit0·Job0·source-post true다. [CAL 자연종료→CPU 채점 자동 연결](../qa-output/thread7b-ThreadCAL37-savedDEV32-score-v1/closed-CAL37-to-savedDEV-continuation-v1.json)은262.938초로 대기를 포함하며 실제 CPU 계산시간과 구분한다. 평가분리와 기존노출·official split unknown·TRAIN 과거fit 가능성·내부 독립성 미확인, domain/CAL수·그룹 confound를 보존한다. 현재 준비가 완료돼 실행을 기다리는 새ML은0이며 다음 TRAIN bbox regression 입력을 검토 중일 뿐 실험 준비·실행 완료를 뜻하지 않는다. domain과 CAL수/그룹 변화의 confound, 원official split null·TRAIN 과거fit 가능성·내부 독립성 미확인을 보존한다. 새DEV·ZIP 변경은 없고 결과를 미리 주장하지 않는다.
