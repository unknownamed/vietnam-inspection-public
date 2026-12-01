최신 확정 · native문맥 CAL→query→GT·저장진단 완료, 원목표 미달

[Thread T6 원GT 결과](../qa-output/thread7b-T6-endtoend-score-v1/Root-score-v1.json)는 같은 노출DEV32(불량14/정상18)·원27GT에서 TP8/FN6/FP11/TN7이다. native 예측45박스의 위치 매칭0/27·정밀도0/45이며 common5 경로에서40개는 유형을 예측하고5개는 미분류로 남았다. 이에 종단 macro F1은 미완결 null이고, geometry가 매칭된 typed GT도0개라 그 조건부 F1도 null이다. 정답ROI를 제공한 기존26/27·macro F1 .961039는 별도의 조건부 실험이며 같은 운영 조건의 결과로 대체·합산하지 않는다. 목표 충족·현장 자격·새제품 교체를 주장하지 않는다.

실제 새forward328회는 검출288+유형40, optimizer0이다. 원 [추론 부모](../qa-output/thread7b-T6-endtoend-native32-v2/00000000-0000-4000-8000-ab7a7ab17eaa.json)는788.734초·worker726.970초에 닫혔고 두 runtime/소유 정리·source-post·SSH종료를 확인했다. [Owned CPU2 원GT 채점](../qa-output/thread7b-T6-endtoend-score-v1/owned-CPU-score-completion-v1.json)은2.828초·exit0·Job잔여0·source-post true이며 [유한 자동 연결 영수증](../qa-output/thread7b-T6-endtoend-score-v1/closed-T6-score-continuation-v1.json)은 실제 추론 자연종료→동일GT 성공을 보존한다. 이 경로를 전체 자율 개발순환 완료로 확대하지 않는다. 저장 지도 진단까지 완료했으며 학습 원인은 확정하지 않았다.

446계열도 [같은 원GT 채점](../qa-output/surface7b-lastnorm446-mixed522plus342-score-v1/Root-score-v1.json)과 [고정gate](../qa-output/surface7b-lastnorm446-mixed522plus342-score-v1/scored-gate-decision-v1.json)까지 완료했다. 같은DEV32(불량12/정상20)·원20bbox에서 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3·AUROC.8083333, CAL64 MAX cut8.866493225097656 strict>다. 검증된522 map을 재사용하고 새342만GPU2/CPU8–11에서884.828초에 완료한 뒤 [Owned CPU2 원GT](../qa-output/surface7b-lastnorm446-mixed522plus342-score-v1/owned-CPU-score-completion-v1.json)7.281초·exit0·Job0·source-post true로 [자동1회 연결](../qa-output/surface7b-lastnorm446-mixed522plus342-score-v1/closed-tail-score-continuation-v1.json)을 닫았다. 채점의 추가7B·optimizer·SSH는0이다. 원 f3d 실패의 runtime-postexit false·실제 총호출 미확인은 그대로 보존한다. 64/446은 같은 고정 검출·위치 지표이며 gate false로 원best를 유지하고 동일 설정 연장·cut sweep을 하지 않는다.

[T6 저장지도 진단](../qa-output/thread7b-T6-postscore-diagnosis-v1/Root-independent-completion-and-interpretation-v1.json)은 원27GT 중23개가 고정cut 초과 patch와 교차하지 않고 나머지4개도 활성 영역이 약2.6–5.0%로 작음을 확인했다. 학습 원인이나 모델 계열의 상한을 확정한 것은 아니다. 기존 D10 head의 같은Thread32 비교도 [원27GT 채점](../qa-output/thread7b-D10-headchange-score-v1/Root-score-v1.json)까지 완료했다. TP14/FN0/FP18/TN0·위치6/27·native예측533·정밀도6/533(1.1257%)로 T6 대비 TP+6·위치매칭+6이지만 FP+7과 예측45→533 증가를 함께 보존한다. 사전gate false로 미채택이며 원best·제품과 기존 D10 Surface 검출0/12·위치0 실패를 유지한다. typed160/미분류373이어서 종단 F1은 null이다. geometry 매칭된6개(유형별1/5)의 조건부6/6·macro F1=1은 선택된 분모에만 해당하며 종단 유형 성능으로 승격하지 않는다.

실제448forward는 검출288+유형160, optimizer0·PNG재전송0·새CAL0이다. [ML 부모](../qa-output/thread7b-D10-headchange-native32-v1/00000000-0000-4000-8000-b0dd2dd876f7.json)는GPU3/CPU0–3에서854.344초에 닫혔고 두 runtime/소유 정리·source-post·SSH종료를 확인했다. [공통 owner 완료](../qa-output/reviewed-project-continuation-v1/owned-continuation-completion-v1.json)는867.344초·exit0·Job0·source-post true이며 같은 호출의 새ML→정리→Owned CPU2 GT(3.062초·exit0·Job0)→저장진단3단계를 실제 마쳤다. 메인 턴·예약을 기다리지 않았고 다음 작업이 미준비라 종료했으며 전체 자율 개발순환 완료를 뜻하지 않는다.

정상8 비교는 [같은Thread32/원27GT 채점](../qa-output/thread7b-D10-normal8-query-score-v1/Root-score-v1.json)까지 실제 완료했다. TP11/FN3/FP0/TN18·위치4/27·예측34·정밀도4/34다. D10의14/0/18/0·위치6/27·예측533 대비 TP−3·위치−2·FP−18과 박스정밀도 상승을 함께 보존한다. 사전gate(TP≥14·FP≤11·위치≥6·정밀도≥6/533)는 false로 미채택이며 원best·제품·목표를 유지하고 동일 설정 연장·cut sweep은 하지 않는다. typed34/미분류0이지만 종단 macro F1은 .1212121212다. geometry 매칭된 typed support는 [0,4]여서 조건부 macro F1은 null이며 4/4를 전체 유형 성능으로 승격하지 않는다.

[정상8 특징72→CPU4 fresh200](../qa-output/thread7b-D10-normal8-CPU200-v1/Root-closed72-to-training200-reconciliation-v1.json)과 원CAL576 기록을 보존한다. 음성4096행 추가·negative34560·positive5841·원GT76·기존stats 유지로 기존 D10보다 음성 노출819,200회가 늘어 계산량 일치 비교가 아니다. normal8에서는 양성 문맥을 동시에 바꾸지 않았다. 실제 새query322forward(검출288+유형34)·optimizer0는 GPU3/CPU0–3 부모786.078초에 닫혔고 두 runtime/소유 정리·source-post·SSH종료를 확인했다. [Owned CPU2 동일GT](../qa-output/thread7b-D10-normal8-query-score-v1/owned-CPU-score-completion-v1.json)는2.844초·exit0·Job0·source-post true이며 [같은 호출 자동 연결](../qa-output/thread7b-D10-normal8-query-native32-v1/finite-query-to-GT-completion-v1.json)로 완료했다. 전체 자율 개발순환 완료를 뜻하지 않는다.

다음 native문맥 변경은 모델 출력 전에 원Thread TRAIN10/GT20 native격자의 양성47tile·5006행을 metadata로 고정했다. [실제47특징](../qa-output/thread7b-native-TRAIN-positive-feature47-v1/00000000-0000-4000-8000-3a8cf3086061.json)은 GPU2/CPU8–11에서182.593초·82,018,304바이트·optimizer0·두 정리/source-post/SSH종료로 닫혔다. [CPU4 fresh200 연결](../qa-output/thread7b-native-TRAIN-context-CPU200-v1/feature-to-training-completion-v1.json)도 전체39.468초에 완료했다. 원Surface 양성2795/GT56·음성34560을 유지하고 Thread crop3046행을 native5006행으로 교체해 양성7801·원GT76·rowviews8,472,200이며 양성노출392,000회 증가로 계산량 일치 비교가 아니다. [실제 head binding](../qa-output/thread7b-native-TRAIN-context-CPU200-v1/head-binding-v1.json)은 닫혔고 HEAD/cut를 소스 literal로 복제하지 않는 CAL→query→동일GT 데이터 연결까지 실제 완료했다. DEV튜닝은 없다. 자원 부족·화면·게시가 관문은 아니며 이전 GPU3 추론과47특징 GPU2 추론의 동시 중첩은 주장하지 않는다. [비교 조건·유형 분모·후속 한계](thread7b-normal8-native-context-2026-10-18.md)를 별도로 기록했다.

[native-context 실제 원GT 결과](../qa-output/thread7b-native-context-head-evaluation-v1/score/Root-score-v1.json)는 같은Thread32(불량14/정상18)·원27GT에서 TP14/FN0/FP2/TN16이다. native63예측·truncation0에서 위치6/27(22.222%)·정밀도6/63(9.5238%)다. 주대조 normal8의11/3/0/18·위치4/27·예측34·정밀도4/34보다 TP+3·위치+2이지만 FP+2와 박스정밀도 악화를 함께 보존한다. 보조 D10의14/0/18/0·위치6/27·예측533보다 FP·정밀도는 개선했지만 주대조를 바꾸지 않는다. 사전 실험gate(TP≥14·FP≤11·위치≥6·정밀도≥6/533)는 true다. 원목표95%/정상오탐≤2%·위치/정밀도90%·유형F1 .90은 충족하지 못했고 Surface best·normal8·A512·R18 제품 자동교체는 없다. [실험gate 통과 후보 설정](../configs/comparison/thread7b-native-context-candidate-v1.json)으로 별도 보존한다.

common5에서는 매칭6/예측52·잘림11로 유형52/63·미분류11이며 종단 macro F1은 null이다. 매칭된 typed support [0,6]이므로 조건부 macro F1도 null이고 6/6을 전체F1로 쓰지 않는다. 실제 검출288+유형52=340encoder·optimizer0·query 부모806.156초, 원CAL576은261.593초·cut14.381462097167969 strict>로 닫혔다. 두 runtime/소유 정리·source-post·SSH종료 뒤 동일GT CPU2 3.172초를 잇는 [전체 CAL→query→GT](../qa-output/thread7b-native-context-head-evaluation-v1/loop-completion-v1.json)는1,080.828초에 실제 완료했다. 전체 자율 개발순환 완료는 아니다.

[저장 결과 진단](../qa-output/thread7b-native-context-postscore-diagnosis-v1/diagnosis-result-v1.json)도 새모델·GT matching0으로 완료했다. 원GT27 중 성공6, 미매칭21은 후보와 교차0인8개와 교차하지만 IoU<.5인13개다. 클래스0 GT10은 모두 미검출이고 매칭6은 클래스1이다. 진단 child wall은0.015초이며 [owned 진단 연결](../qa-output/thread7b-native-context-postscore-diagnosis-v1/owned-diagnostic-completion-v1.json)의552.078초는 대기 포함으로 진단 계산시간이 아니다. exit0·Job0·source-post를 확인했고 학습 원인은 확정하지 않았다.

Thread CAL37은 [실제333forward](../qa-output/thread7b-native-context-ThreadCAL37-v1/00000000-0000-4000-8000-f5b8ba42424c.json)를 GPU2/CPU4–7/Torch4에서841.453초·optimizer/유형/DEV0으로 완료했다. 두 runtime/소유 정리·source-post·SSH종료를 확인했고 [CAL37 MAX binding](../qa-output/thread7b-native-context-ThreadCAL37-v1/cal-binding-v1.json)의 cut16.259315490722656 strict>를 고정했다. [같은 저장 DEV32/원27GT CPU 채점](../qa-output/thread7b-ThreadCAL37-savedDEV32-score-v1/Root-score-v1.json)은 TP12/FN2/FP1/TN17·위치3/27·예측48·정밀도3/48(6.25%)이며 common5는3매칭/42예측이다. 기존 native후보14/0/2/16·위치6/27·예측63·정밀도6/63 대비 TP−2·위치−3·FP−1·정밀도 악화다. 유형은 원예측과 exact 일치한2개만 재사용하고46개는 미분류여서 종단 F1은 null이다. gate false로 미채택하며 기존 native 실험후보·normal8·Surface best·제품을 유지한다.

동일288개 지도를 각1회·총23,168,848바이트 읽어 geometry를 다시 봉인한 뒤 GT를 연결했고 추가모델·head·유형·optimizer·SSH는0이다. [Owned CPU2 채점](../qa-output/thread7b-ThreadCAL37-savedDEV32-score-v1/owned-CPU-score-completion-v1.json)은1.015초·exit0·Job0·source-post true다. [CAL 자연종료→CPU 채점 자동 연결](../qa-output/thread7b-ThreadCAL37-savedDEV32-score-v1/closed-CAL37-to-savedDEV-continuation-v1.json)은262.938초로 대기를 포함하며 실제 CPU 계산시간과 구분한다. 평가분리와 기존노출·official split unknown·TRAIN 과거fit 가능성·내부 독립성 미확인, domain/CAL수·그룹 confound를 보존한다. 현재 준비가 완료돼 실행을 기다리는 새ML은0이며 다음 TRAIN bbox regression 입력을 검토 중일 뿐 실험 준비·실행 완료를 뜻하지 않는다. domain과 CAL수/그룹 변화의 confound, 원official split null·TRAIN 과거fit 가능성·내부 독립성 미확인을 보존한다. 새DEV·ZIP 변경은 없고 결과를 미리 주장하지 않는다.

[Postscore planning v2](../qa-output/thread7b-D10-postscore-planning-once-v2/owned-planning-completion-v1.json)는Root callback으로 읽기 전용 개선안 준비1회를48.109초·exit0·Job0·source-post·공통lock 해제까지 완료했다. provider request1/success1·보고21,267 tokens·unknown usage0이며 요청은gpt-6.1-sol/high였지만 실제 turn_context는 관측하지 못했다. 반환은 누락입력 metadata 자격1개를 요청한 JSON data로 코드·ML 실행 권한은 없다. 그 진단은 독립 normal8 입력 준비에서 완료돼 반복하지 않고 추가 계획 호출도 하지 않는다.

아래는 당시 기록이며 위 확정 결과와 각 원 영수증을 우선한다.

---

최신 실제 종료 · 446평가 IO 보호 중단과 T6 새버전 실제 시작

446전용 새864 평가의 [원 부모 영수증](../qa-output/surface7b-lastnorm446-adapted-stream864-v1/00000000-0000-4000-8000-dccf2a640780.json)은1,247.922초 후 failed다. 마지막 guardian snapshot은 IO PSI full1.81>고정한도1.0, memory/CPU PSI0·가용RAM86.7166GB였고 우리 작업부터 중단했다. 두 소유 정리·source-post·SSH종료는 확인했으나 runtime-postexit false·최종worker result 부재·총forward 미확인을 보존한다. [종료 후 정확한 소유 관측](../qa-output/thread7b-T6-endtoend-native32-v2/Root-actual-owned-progress-v1.json)의 remote metadata522개는 미자격일 뿐 전체864 완료·정확한 호출 수·GT성능을 뜻하지 않는다. 실패를0점으로 쓰거나 전체864를 그대로 재실행하지 않는다. 기존64계열의 동일GT 미채택·원최선 유지 결정도 바꾸지 않는다.

T6는 원 missing `reference_bank_recomputed=false` profile 항목만 새버전에서 보완했다. [새 준비](../qa-output/thread7b-T6-endtoend-native32-v2/00000000-0000-4000-8000-ab7a7ab17eaa-preparation.json)는3.938초·PNG재전송0·metadata7,537,506바이트로 닫혔고 GPU3/CPU0–3 worker가 실제 시작됐다. 04:05:58Z [소유 관측](../qa-output/thread7b-T6-endtoend-native32-v2/Root-actual-owned-progress-v1.json)에서 정확한 UID/시작시각/cwd/PGID/private cgroup, GPU13,754MiB·cgroup 약1.237GB를 확인했다. 당시 저장metadata4개도 아직 미자격이다. 원7B·두 head를 원native Thread32·원27GT의 end-to-end 비교로 연결하고 [실제 채점 waiter claim](../qa-output/thread7b-T6-endtoend-score-v1/waiter-once-claim-v1.json)으로 종료·정리 후 채점을 기다린다. 아직 검출·유형 metric이나 채택 결과는 없다. 원T6 preworker 실패·기존조건부 유형 결과를 보존하며 새 실행을 전체 자율 개발순환 완료로 확대하지 않는다.

아래는 당시 기록이며 위 최신 상태와 각 원 영수증을 우선한다.

---

최신 확정 비교 · 무라벨64 적응 후 동일 원GT 미채택, 기존 최선 유지

64계열 적응→동일fresh200→93+771의 공식864map 비교는 [동일 원GT 채점](../qa-output/surface7b-lastnorm64-closed771-readback-v3/Root-score-v1.json)과 [고정gate 결정](../qa-output/surface7b-lastnorm64-closed771-readback-v3/scored-gate-decision-v1.json)까지 닫혔다. 같은 노출DEV32(불량12/정상20)·원20bbox에서 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3이다. CAL64 사진MAX cut8.835371971130371 strict>를 유지했고 DEV GT로 cut을 정하지 않았다. AUROC.808333은 원 대조.804167보다 소폭 높지만 고정 검출·위치는 같고 위치 gate를 충족하지 못해 미채택이다. 원GTweighted200 최선·제품을 유지하며 동일 학습/평가·cut sweep 연장을 하지 않는다.

마지막 [481map 보호 수신](../qa-output/surface7b-lastnorm64-closed771-readback-v3/closed771-readback481-receipt-v1.json)은38,816,177바이트/71.203초, 새 소유 부재 관측2회·source-post·SSH종료를 확인했다. 기존93+앞서 수신한290은 재사용해 이 복구의 새ML/optimizer는0이다. [Owned CPU2 채점](../qa-output/surface7b-lastnorm64-closed771-readback-v3/owned-CPU-score-completion-v1.json)은5.282초·exit0·Job잔여0·source-post true로 완료했다. 원5019 부모의 failed는 readback 실패 이력으로 남기되 실제771 계산 완료와 runtime-postexit true를 분리한다. 별도readback v1 ModuleNotFoundError와v2 FixedHelperFailure의 내부 PermissionError는 모두0바이트 수신 실패로 보존한다. 이전765·458의 runtime-postexit false·원 실제 총forward 미확인도 그대로이며 새 성공으로 덮어쓰거나0점·0회로 바꾸지 않는다. application 수신량은 물리IO 원인·실측량을 뜻하지 않는다.

독립446은 [실제343→보호수신→fresh200→새864 ML 전환](../qa-output/surface7b-lastnorm446-stream864-score-v1/Root-actual-closed200-to-nextML-transition-v1.json)을 확인했다. 실제 생성된446 head200과 통계에 바인딩한 새446 평가가GPU2에서 진행 중이며64계열 map 재사용은0이다. 현재446 전체864 완료·원GT 성능·채택은 아직 주장하지 않는다. T6의 첫 준비는 worker 이전에 실패했고 소스 보완 중이므로 T6 실행 시작으로 쓰지 않는다. 현재 진도는 해당 원 영수증을 우선하고 전체 자율 개발순환 완료로 확대하지 않는다.

아래는 당시 기록이며 위 확정 결과와 각 원 영수증을 우선한다.

---

게시 전 최신 보완 · 446 첫343 추출과64 잔여771의 두 실제ML 세션 동시 활성

[03:28:23Z 실제 병렬 소유 영수증](../qa-output/surface7b-lastnorm446-prefix87-head200-handoff-v1/Root-actual-parallel-execution-receipt-v1.json)은446의 첫343 새forward 작업(GPU2/CPU8–11)과 기존64계열 잔여771 작업(GPU3/CPU4–7)의 worker·guardian 네 소유를 UID/시작시각/cwd/PGID/cgroup으로 확인했다. 두 GPU worker는 각각13,754MiB, cgroup 메모리는 약1.33/1.17GB였고 당시 memory/CPU/IO PSI는0이었다. 두 실제ML 세션의 동시 활성이며 CUDA kernel 중첩 초수는 미측정이다. 선택적 옛 파일명 glob 관측의 raw0은771 진도0을 뜻하지 않아 진도 수로 쓰지 않는다.

446 경로는 첫343 추출→두 소유 정리/runtime/source-post/SSH종료→prefix87 약544MB 보호수신→fresh200을 자동 연결하도록 실제 시작됐다. 현재 전체343·새head200 완료를 주장하지 않는다. phase2의446 전용 새864map은 새head의 실제 checkpoint 동적binding·채점 소스를 별도로 준비하며, 미래 checkpoint를 만들거나64계열 map을446 결과로 재사용하지 않는다. 전체864·성능·채택·전체 자율순환 완료는 미확정이고 원best·제품·모든 원 실패/비용을 보존한다. 이 독립446 실행은64GT·UI·게시를 기다리지 않았다.

아래는 당시 기록이며 위 최신 실제 관측과 원 영수증을 우선한다.

---

최신 실행 · 독립 TRAIN446 적응 완료, 64계열 잔여771 평가·동일GT 대기와 구분

독립 무라벨 TRAIN446 wholephoto 적응은 실제 학습·정리까지 완료했다. 원7B를1회 적재하고 적격 clean teacher64를 재사용해 새teacher382+student446=새828forward,4norm/16,384파라미터를 AdamW446회 갱신했다. worker710.239초·부모767.094초, 두 소유 잔여0 감사·source-post·SSH종료를 확인했다. 원 preworker 실패와 ML0 근거는 보존하며 실패를 성공으로 덮어쓰지 않았다. [실제446 완료](../qa-output/surface7b-expanded-lastnorm446-v1/Root-side-completion-v1.json). 동일 원TRAIN/REF/CAL/DEV의 [후속 입력 엔트리](../qa-output/surface7b-lastnorm446-adapted-downstream-preparation-v1/next-downstream-entry-v1.json)와 closed-final446 binding은 준비됐지만 적응 후1207 특징 실행 소스에 바인딩이 필요하다. 새 다운스트림ML은 미시작이며 원GT 성능·채택도 미확정이다. 이 독립 준비를64계열GT·UI·게시의 완료까지 기다리게 하지 않는다.

64적응 계열의 prefix87수신→fresh head200 완료는 유지한다. 후속 map-stream은272.829초에 IO PSI full1.36>고정한도1.0으로 우리 작업부터 중단했고 원 parent failed·runtime-postexit false·총forward 미확인과 비용을 보존했다. 두 소유 정리·source-post·SSH종료는 확인했다. [원 중단 기록](../qa-output/surface7b-lastnorm64-adapted-tail860-maps-v1/Root-IO-stop-and-failed-terminal-reconciliation-v1.json). 별도 [스키마·payload 검증된93 map 보호 수신](../qa-output/surface7b-lastnorm64-adapted-stream-partial-inventory-v1/Root-qualified93maps-receive-result-v1.json)은7,497,283바이트/25.140초를 실제 수신·검증했으며 원 미확인 총forward를0이나 전체864완료로 바꾸지 않는다.

새 잔여771 전용 처리는 GPU3/CPU4–7에서 실제 시작됐고 [정확한 소유 관측](../qa-output/surface7b-lastnorm64-adapted-missing771-maps-v2/Root-actual-owned-missing771-observation-v1.json) 당시 활성 상태였다. 기존93 map·head200·진단은 반복하지 않고 PNG재전송0·동일 사진의 retained FD/RGB 재사용만 추가한 최소IO 변경이다. application IO 감소와 물리IO 압력의 원인 확정은 다르며 보호 기준을 완화하지 않는다. [동일GT 대기 소스 동결](../qa-output/surface7b-lastnorm64-adapted-mixed864-score-v1/Root-source-freeze-v1.json)124핀 아래 자연종료→소유정리/source-post/SSH종료→93+771의 같은 원GT/고정gate를1회 실행할 waiter가 실제 armed됐다. 현재 진도는 원 영수증을 우선하며 전체864완료·GT결과·성능개선은 아직 주장하지 않는다. 기존best·제품·모든 실패/비용을 유지하고 이 한정 연결을 전체 자율 개발순환 완료로 확대하지 않는다.

아래는 당시 기록이며 위 최신 상태와 각 원 영수증을 우선한다.

---

최신 후속 · 적응 특징 추출 IO 보호 중단, 보존 prefix87 수신→fresh200 연속 완료·평가 미확정

적응 특징1,207 추출은609.922초에 IO PSI full_avg10 1.34가 해당 profile 한도1.0을 넘어 우리 작업부터 중단됐다. 당시 가용RAM86.88GB·memory/CPU PSI0·GPU free19.44GiB였으며 원 parent failed·runtime-postexit false와 총 forward 미확인을 보존한다. 미확인을0으로 바꾸지 않는다. 두 소유 정리·source-post·SSH 종료를 확인했고 같은 전체1,207을 자동 반복하지 않는다. [보호 중단 원장](../qa-output/surface7b-lastnorm64-adapted-feature1207-v1/Root-IO-stop-reconciliation-v1.json).

[부분 결과 원장 v2](../qa-output/surface7b-lastnorm64-adapted-partial-inventory-v1/partial-inventory-result-v2.json)는 실제 sealed91개를 확인했다. REF32+TRAIN55의 compact87개는 원33,259행·544,915,456바이트이며 CAL4개도 보존했다. 미완료는CAL572+DEV288=860개다. 이 inventory의 feature payload 읽기는0이며 전체 추출 완료·성능 자격을 뜻하지 않는다. 회복 시점 두 표본의 IO/memory/CPU PSI0·가용RAM88.27/88.25GB는 당시 관측으로 영구적인 입장 통과가 아니다.

[보호 수신](../qa-output/surface7b-lastnorm64-adapted-prefix87-transfer-v1/transfer-receipt-v1.json)은 실제87개·544,915,456바이트를251.937초에 FD identity·SHA 검증과 함께 완료했고 source-post·SSH 종료를 확인했다. 이어 같은 호출의 materialize→기존 owned CPU4 fresh200도 [실제 학습 완료](../qa-output/surface7b-lastnorm64-adapted-local-head-v1/owned-training-completion-v1.json)로 닫혔다. 부모42.453초·worker wall41.828초/CPU118.031초, 실제200회 갱신·원33,259행·optimizer 행 노출6,651,800회·원GT56/class50:50을 유지했다. 적응 특징에서 mean/std를 새로 계산했고 새7B 호출·CAL/DEV fit은0이다. Job 잔여0·source-post true이며 [한 호출 연속 영수증](../qa-output/surface7b-lastnorm64-adapted-prefix87-transfer-v1/prefix87-local-continuation-v1.json)을 보존한다.

누락860의 독립 tail map-stream은 원4 CAL+새860과 동일 평가를 유지하며 원 raw 약57.7GB 쓰기를 제거하는 새 소스 준비 단계다. 아직 실행하지 않았다. 전체 평가·UI·게시를 head 학습의 선행조건으로 두지 않았고 이후 동일864/원GT 평가·성능 개선·채택은 아직 미확정이다. 기존best·제품·원 실패/비용을 유지하며 이 유한 연속 실행을 전체loop 완료로 확대하지 않는다.

아래는 당시 기록이며 위 최신 상태와 각 원 영수증을 우선한다.

---

# Surface 채널 어댑터와 실제 연속 실행 연결

2026-10-18 개발 기록이다. 선정 DINOv3-7B와 기존 Surface 최선·제품을 보존하고, 원 특징의 채널별 가중치만 학습하는 제한 비교를 수행한다. 기존 후보 탐색이나 양자화 비교를 다시 시작하지 않는다.

원 7B 특징과 최선 residual32 head·정규화 통계는 고정했다. 학습 변수는 4,096개이며, `g = exp(0.1*tanh(a))`를 원 L2 특징에 곱하고 다시 L2 정규화한 다음 기존 통계와 head를 적용한다. ±0.1은 L2 정규화 전 log-gain의 한도다. 원 head의 가중치나 backbone을 학습한 실험으로 표현하지 않는다.

원 33,259행은 불량 TRAIN 43사진의 양성 2,795행·원 GT 밖 weak-negative 14,080행과 기존 REF 정상 32사진의 16,384행으로 구성된다. REF를 TRAIN-only라고 바꾸지 않는다. CAL·DEV의 학습 사용은 0이며 새 REF 등록도 없다. GT56 기여도·class 50:50·seed·기존 통계·같은 원 GT 채점 계약을 유지했다. Fresh AdamW 200회, lr 0.01, 512행 microbatch 87개에서 기울기를 누적하고 전체 한 pass마다 한 번 갱신했다. 최종 200회만 평가하고 checkpoint 50/100/200·optimizer·CPU RNG를 보존한다.

첫 ReviewedDevelopmentLoop 연결은 학습 자식을 재개하기 전에 소유 관측에서 중단됐다. 원 실패의 loop 예약 미확인 값과 worker source-post false를 보존한다. 별도 private Job 소형 진단에서 `QueryInformationJobObject(NULL)`의 root Job 목록에 nested Job 자식이 없는 현상을 8/8 표본에서 확인했다. 원 실행은 예외 코드가 저장되지 않아, 이 재현을 원 실행의 완전한 인과 증명으로 쓰지 않는다. 기존 실패를 지우거나 자원 부족·모델 성능 0으로 바꾸지 않았다.

새 학습 v2는 원 suspended child CPU 0·재개 전 오류 위치·두 Job 잔여 0·worker claim/출력 부재를 확인한 경우에만 별도 fresh 실행을 허용한다. 과학 계산식은 그대로이며 원 소스·claim·STOP을 보존했다. 연속 실행기 수정 때문에 준비된 학습을 미루지 않고 v2의 기존 독립 실행기로 먼저 학습했다.

실제 로컬 CPU4/Torch4·private Job 한도 8GiB에서 부모 114.234초, worker 113.593초에 완료했다. 시작 시 가용 RAM은 42,901,213,184바이트였다. 실제 a 200회 갱신·forward/backward 각각 17,400회·optimizer 행 노출 6,651,800회이며, 원 특징 544,915,456바이트를 한 번 읽었다. 원 TRAIN 행 노출 3,375,000회와 REF 행 노출 3,276,800회를 구분한다. 초기 TRAIN 64행의 기존 함수와 최대 logit 차이 7.62939453125e-6은 사전 허용 1e-5 이내였다. 기존 head·통계 SHA는 그대로이고 자식 Job 잔여 0·source-post를 확인했다. 최종 어댑터 checkpoint SHA는 `691e9d2bf88e3bb00e06db688dbb6fabd4c95e3714731c5edbf6c3f947566b03`이다.

채널 어댑터 평가는 같은 CAL64/DEV32(불량12·정상20)/원20bbox와 기존 864개 native 타일 특징을 재사용한다. 이미지 점수는 사진별 MAX, cut은 정상 CAL만의 MAX, 비교는 strict `>`다. 원 IoU≥0.5·1:1 위치 채점을 유지한다. 사전 채택 gate는 TP≥3·FP0·위치 매칭≥3/20·예측 박스 정밀도≥2/3이다. 기존 최선은 TP3/FN9/FP0/TN20·위치2/20·예측3·정밀도2/3이다. 학습 손실 감소만으로 채택하지 않는다. 새 7B 추출·DEV 임계값 탐색·동일 설정 연장은 하지 않는다.

연속 실행기 v2는 이미 닫힌 200회 학습 영수증을 초기 입력으로 받아 검토된 binding→자원 입장→동일 특징 평가→두 소유 정리·source-post/SSH 종료→원 GT 채점→저장 출력 진단을 연결한다. root Job에서 검증한 실제 private commit만 가용 RAM에 더하며, 목록 밖 nested 자식은 0바이트로 보수적으로 계산한다. 개별 기존 실행기의 정확한 Job 소유·보호·정리 검사는 유지한다. 이 한정 연결을 전체 무인 개발순환이나 실제 ML 병렬 실행으로 표현하지 않는다.

실제 CPU 평가 worker는 CAL 576개·DEV 288개로 총 864개 공식 map과 진단용 1회 head 호출을 완료했다. worker 368.083초, 부모 393.281초이며 새 backbone forward·head optimizer 갱신은 0이다. 종료 후 추가 telemetry가 이미 종료된 worker의 identity를 읽다가 `FileNotFoundError`를 내어 runtime post-exit 확인은 false, 부모 상태는 실패로 남았다. 이 오류를 원 환경이 변경됐다는 증거나 성능 0으로 해석하지 않는다. 저장된 864개 map의 원 GT 채점은 별도 조건부 자격으로 완료했다. TP3/FN9/FP0/TN20·원 위치 2/20·예측3·정밀도2/3, AUROC 0.85이며 CAL64 cut은 8.618819236755371, strict `>`다. 기존 최선과 검출·위치가 같고 사전 numeric gate는 false여서 미채택하며, 원 runtime post-exit false·부모 실패와 앞선 실패를 보존한다. [조건부 GT 결과](../qa-output/surface7b-two-closed-workers-qualification-v4/CPU-conditional-Root-score-v4.json)의 adoption은 blocked다. [Owned 채점 완료](../qa-output/surface7b-two-closed-workers-qualification-v4/owned-score-completion-v4.json)는 6.562초·exit0·Job 잔여0·source-post true, 새 ML·SSH0을 확인했다. 같은 200회 학습·864 평가·GT 채점·cut sweep은 반복하지 않는다. [원 평가 영수증](../qa-output/surface7b-channel-adapter-eval864-v4/00000000-0000-4000-8000-f4e6c531d511.json)과 [완료 worker 결과](../qa-output/surface7b-channel-adapter-eval864-v4/00000000-0000-4000-8000-f4e6c531d511/worker-result.json)를 보존한다.

독립 무라벨 작업은 원 TRAIN 446개 적격 wholephoto에서 seed·원 SHA로 64장을 고정하고, 라벨·GT·crop을 모델 입력에서 제외했다. 기존 감독 노출과 근접 중복 미확인은 보존했다. 실제 GPU worker는 원 7B를 한 번 적재해 전체 사진을 bilinear 512×512로 변환한 clean teacher 64개를 먼저 생성한 뒤, 같은 모델의 마지막 block norm 4개만 fresh AdamW로 64회 갱신했다. teacher 64회·student 64회로 총 128 forward이며 worker 166.982초, 부모 181.454초다. 최종 delta SHA는 `c0ac975069d4f35468e030ce88a49f1337683284e89db78218ed3cbd8279c229`이다. 계산 완료와 별개로 POST_AUDIT helper 실패 때문에 [원 부모 영수증](../qa-output/surface7b-unlabeled-lastnorm64-v2/00000000-0000-4000-8000-887199e2dea7.json)의 cleanup은 false이며, 새 읽기 전용 후처리에서 검증된 guard를 불러온 뒤 정확한 spec의 GPU 식별자를 전달하는 한 곳을 보완했다. 추가 모델·optimizer 호출 없이 두 소유/GPU 정리·원 runtime post-exit·source-post·SSH 종료를 확인하고 teacher64·update64·checkpoint1/32/64·최종 delta를 회수했다. 원 부모 실패·cleanup false는 그대로이며, 별도 보완 영수증의 완료와 구분한다. 추가 회수는 4.844초였고 다음 다운스트림 비교는 아직 미실행이다.

별도 [종료 후 읽기 전용 보완 관측](../qa-output/surface7b-channel-adapter-eval864-v4/Root-two-terminal-owned-supplement-and-postexit-raw-v1.json)은 두 작업 모두 cgroup·cwd 소유 잔여 0을 두 차례 확인했고, GPU 작업의 runtime post-exit 검증 완료 원문도 보존했다. CPU의 runtime 확인 실패와 GPU 부모의 원 실패를 덮어쓰지 않는다. CPU·GPU worker 생존 시간은 실제로 겹쳤으나 엄격한 kernel 실행 중첩 초수는 측정하지 않았다.

무라벨 적응 모델의 다운스트림 특징 추출은 실제 prepare를 마치고 execute를 시작했다. 원 TRAIN 55 crop·REF 288타일·CAL/DEV 864타일로 총 1,207개 새 forward·optimizer0 계약이며, 원 고정본체 특징을 적응 특징으로 재사용하지 않는다. 입력 455,326,185바이트 전송·검증은 63.906초에 완료했고 GPU2/CPU4–7·Torch4·private40GiB를 사용한다. 입장 후 기록은 가용 RAM 88,040,464,384바이트·선정 GPU free 33,201MiB/util0·memory full/CPU/IO PSI0·디스크 111,477,334,016바이트다. [실제 소유 관측](../qa-output/surface7b-lastnorm64-adapted-feature1207-v1/Root-actual-owned-feature1207-observation-v1.json)은 정확한 worker·guardian 소유를 확인했으며, 그 시점 완료 metadata0·terminal false였다. 현재 진도는 원 영수증을 우선하며 1,207개 완료나 성능 개선으로 표현하지 않는다. 이후 새 TRAIN/REF 통계·fresh head 200회·동일 864 평가·원20bbox 채점은 별도 준비 중으로 아직 실행하지 않았다. 원 대조 캐시·기존 최선·제품 기본값을 유지한다.

원95% 이미지 검출·정상 오탐2%·위치 재현율/박스 정밀도 각90%·지원 유형 macro F1 .90을 유지한다. 작은 노출 DEV의 개발 비교이며 독립 FINAL·공장 성능·전 제품군 지원을 입증하지 않는다. 기존 Surface native9·Casting·Thread 조건부 유형·R18 제품, 실패·비용·노출 이력과 최고 저장물은 보존한다. 평가 구성 변화가 없어 공유 사진 ZIP은 다시 올리지 않는다.
