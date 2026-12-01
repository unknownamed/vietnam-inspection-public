# 선정7B residual32 위치·GT문맥25% 유형 진행 · 2026-10-18

## 최신400회 평가·실제 최소 자동 연결

추가학습400회 head의864 호출을398.812초에 완료했다. 원 특징을 재사용해 새7B/optimizer 호출은0이며 두 소유 정리·source-post·SSH 종료를 확인했다. 같은 CAL cut17.4913272857666·strict `>`와 원GT 채점은 **TP2/FN10/FP0/TN20·bbox1/20·예측2·정밀도0.5·AUROC0.8166667**이다. [400회 채점](../qa-output/surface7b-residual32-continued400-eval864-v1/Root-score-v1.json), SHA256 `9218d7ae1b3d2069248db2cf0bc8e414aefbe26e51e6e4c682e870e2acf70860`.

200회의 TP3/FN9/FP0/TN20·bbox1/20·예측4·정밀도0.25·AUROC0.7291667에 비해 검출은 악화하고 정밀도/AUROC는 상승했다. 사전400 gate TP≥3/FP0/bbox≥2/정밀도≥0.25는 실패했다. **채점된200회 분기를 실험 최선으로 유지**하고400회 연장·재실행·cut 조정을 하지 않는다. 원95%/2%·위치90% 목표와 제품 자동교체는 달성하지 않았다.

최소 자동 연결은소유 실행8.078초(내부 전환7.828초)에 실제 원GT채점6.375초→108지도 메타데이터 위치 진단→다음 제한 준비 초안을 수행했다. 수동 단계 dispatch나 ML 반복은 없었다. [실제 연결 binding](../qa-output/surface7b-continued400-transition-v1/Root-transition-binding-v1.json), SHA256 `37f28e924bcea006708df9444f22bcf7e3967c9eeca009d8f24b47f9110f6d41`; [전환 결과](../qa-output/surface7b-continued400-transition-v1/transition-result-v1.json), SHA256 `e64dfbedbafbb642591e48e6d5326979e88fe56de42e103d496b6e22c266486e`; 소유 완료 영수증 SHA256 `0eee27afb0c1b15bdd307d92d268339254eb7ae95176459a0077afc2071abdad`.

GT20 중18개에는 above-cut 응답이 없고1개는 응답이 있으나 IoU<0.5였다. 이는 이번 저장물 진단이며7B의 이론적 상한이 아니다. 독립 개발 전체 cycle에 필요한 과학적 레시피 승인·생성코드 검증·격리·새 ML·다음 동일평가·제품 채택 연결은 아직 없다. planning provider 실제 호출은0이다. 최초 metadata preparer-v1은 `true and` 식이 SHA 문자열을 반환해0ML 실패했고, 새 preparer-v2의 bool 래핑·inventory-v3 수정으로 연결했다. 검토된 기존 바이트와 실패는 보존한다.

현재 다음 작업은 원TRAIN56의 선택된 지원/크기와 저장200/400 적합도 비교를 위한 독립 CPU 메타데이터 감사 준비다. 준비된 새ML이나 활성ML은 없다. 아래 미완료·준비 문구는 당시 이력이며 위 실제 평가와 전환 결과가 최신이다.

## 최신 동일 평가 완료 · residual32 제한 개선 분기 채택

CPU missing679 v4 `00000000-0000-4000-8000-429a147fbd2f`를 318.281초에 완료하고 두 정리·source-post·SSH 종료를 확인했다. 기존185+새679=864고유지도를 같은 CAL64/DEV32·원20bbox로 채점했다. [실제 채점 영수증](../qa-output/surface7b-residual-mlp32-eval864-v1/Root-R-score-v2.json)의 SHA256은 `0a41d735d3ed9131ce32862ca43563fac1f67e8ccc66b8db96f8534c0511ca2f`다.

결과는 **TP3/FN9/FP0/TN20·원bbox1/20·예측4·정밀도1/4**, AUROC0.7291666667이다. CAL cut10.280920028686523·strict `>`를 적용했다. matched linear B의 TP1/FN11/FP0/TN20·bbox0/20·AUROC0.7458333 대비 검출·위치는 개선했고 AUROC는 하락했다. 사전 gate TP≥2/FP0/bbox≥1은 통과해 새 실험 분기로 채택한다. 원95%/2%·위치 재현율/정밀도90% 목표는 미달이며 제품 자동교체·현장 자격을 뜻하지 않는다.

유형 T6 `e67e…`는 신규 타인 GPU0 프로세스를 확인해 22.562초에 우리 작업을 먼저 보호중단하고 정리했다. 이후 T7 GPU1/CPU8–11 `00000000-0000-4000-8000-d7681379a4fd`는 100.687초에47 forward 전부를 완료했다. 두 소유/GPU 정리·source-post·SSH 종료를 확인했다. [T7 실행 영수증](../qa-output/type-context47-execution-v7/00000000-0000-4000-8000-d7681379a4fd.json), SHA256 `87398b5459fd1b980266921c61feff91e96a423f30aa5c43a36d512451145e81`.

같은 fresh CPU head200을 4.891초에 학습한 뒤 DEV27 GTROI를 평가해 **정확26/27·혼동행렬[[10,0],[1,16]]·조건부 macroF1 0.961038961038961·유형별 재현율1/0.941176**을 얻었다. 원25/27·macroF1 0.9232954545 대비 개선해 사전 context gate를 통과했다. [CPU200 결과](../qa-output/type-context47-CPU-v1/actual-T7-CPU200-v1/head200/result-v1.json), SHA256 `6837610aa9da2632ff3499a642266ae553a5eecc145d0bc0e5195babe50ef4bd`. GT 위치를 제공한 조건부 유형 평가다. 검출부터의 유형·위치 성능은 미측정(null)이고 정상18장의 ROI 정답을 발명하지 않았다.

로컬 RTX4070Ti/CPU4는 원 residual200의 full-model·optimizer·RNG 상태를 이어201–400의 새200 optimizer update를 실제 완료했다(parent12.812초·peak reserved639,631,360바이트, 약0.60GiB). 5개 파라미터의 step400·새6,651,800행 노출과 CP400 `4ebbdade…`를 보존하고 두 GPU 부재·Job잔여0·source-post를 확인했다. **400회 위치성능은 아직 미측정이며 최고는 채점된200회 분기다.** 다음 병목은 CP400에 같은 CAL/DEV·원GT 평가를 연결할 평가 소스 준비이며 새 학습 완료를 성능 향상으로 바꾸지 않는다. T7은18:01:54 UTC에 종료했고 로컬 학습은18:02:25–18:02:38 UTC에 수행돼 두 GPU 계산 시간은 겹치지 않았다.

아래는 당시 실패·부분지도·준비 이력이며 위 완료 평가가 최신 범위다.

## 실제 학습과 당시 미완료 평가

Surface의 변경은 residualMLP32 head의 용량 하나다. 고정7B 본체 적응이 아니며 같은 33,259행(양성2,795·음성30,464), full-pool 6,651,800행 노출로 CPU4에서 실제200 optimizer update를 44.438초에 완료했다. DEV 결과는 아직 없다. [학습 완료 영수증](../qa-output/surface7b-residual32-local-head-v1/owned-training-completion-v1.json)의 SHA256은 `11a1d0d60a30afd2853a95928e4ee0f7ab2a3d2e3aa487b04d213a8ef67f7fbe`, 연결된 실제 결과는 `6c87632716563737b71315fe2483118c5513da94b0387f044d0986709128c553`다.

원 eval864는 18.672초에 memory pressure로 실패했고, missing-tail은 96.609초에 IO pressure로 실패했다. 원 보고서를 유지한다. 두 실패의 유효 지도는 3+182=185개이고 잔여679개는 CAL391/DEV288이다. 실제 시도 호출 수는 두 실패 모두 미확정이며 고유 지도 수로 대체하지 않는다. [통합 부분지도 인벤토리](../qa-output/surface7b-residual-mlp32-eval864-v1/Root-two-failed-partial-inventory-v2.json), SHA256 `fbc4e40e7454243cc5679f60f202ae652a23b567336339cc1d42c695253252ce`.

## 유형 문맥 실행과 정리

유형 T의 GT문맥25%·47ROI 입력을 준비한 실제 실행 `35c867d3…`은 53.203초 뒤 host memory PSI 0.69 보호조건에서 최종 특징 저장 전에 중단했다. 유형 학습·평가 완료나 검출부터의 종단 성능으로 해석하지 않는다. 원 보고서의 cleanup=false·monitor stale 실패를 보존하고 별도 후속 확인으로 현재 두 소유 정리·우리 GPU 점유0을 확인했다. [정리 보충 영수증](../qa-output/type-context47-execution-v5/Root-poststop-owned-cleanup-supplement-v1.json), SHA256 `b85033f9881e2ca582153c283149a5060aa0451332ad41630db81638bdfd0f21`.

새 T 48GiB capacity profile은 준비됐지만 실행하지 않았다. 2026-10-18 02:27:20–02:27:30 KST 읽기 전용 관측에서 가용 RAM63.65–64.66GB는 80GiB 입장조건보다 낮았고 memory PSI는 마지막 표본0.51이었다. [안정 입장 관측](../qa-output/type-context47-execution-v6/Root-stable-admission-readonly-v1.json).

CPU679 v2 준비도 2026-10-18 02:28:29 KST 가용 RAM49.43GB·memory PSI6.23·IO PSI12.65로 차단됐다. [준비 보고서](../runtime/surface7b-residual32-missing-tail-v2/prepared.json)는 실제 연산 시작 없음·전송0을 기록한다. 이 시점의 우리 계산은 종료 상태다. 후속 02:33:25–02:33:30 KST 관측에서 PSI0으로 회복한 뒤 CPU679 v3를 실제 시작했다. job은 `00000000-0000-4000-8000-9f9c56e6e9ed`, CPU0–3/private12GiB이며 준비 SHA `f3ebbee0…`, 동결 SHA `ed52c92…`·55핀을 사용한다. 기존185개를 재사용하고 잔여679만 이어갔으나 11.766초 뒤 host_memory_pressure로 다시 실패했다. 가용 RAM은 준비 시81.381625856GB에서 중단 시48.410353664GB로 줄었고 memory PSI0.54·IO PSI1.67이었다. [실행 보고서](../qa-output/surface7b-residual32-missing-tail-v3/00000000-0000-4000-8000-9f9c56e6e9ed.json), SHA256 `3c40b316e37fea8a603270645a6af4d3e96ece5e0388729d4cdf8710ad4ed965`는 cleanup=true·두 감사·source-post·SSH 종료를 기록한다. Root 관측 첫 표본은 unit inactive·새 저장지도0이었고 소유 작업 부재를 확인했다([관측 요약](../qa-output/surface7b-residual32-missing-tail-v3/Root-owned679-memory-summary-v1.json), SHA256 `fe00eb07e632decfa9630640821635042df151cc410b7e0eeb38827ad4f42844`). 실제 head 시도 호출 수는 미확정이며 저장0을 호출0으로 바꾸지 않는다. 유효185/잔여679는 그대로이고 새 GT채점은 없다. 추가 자원 재시도를 보류하고 현재 보고서·메타데이터·소스 원인 검토를 진행한다. 자원 확보를 위해 타인 작업을 종료하지 않는다.

## 보존한 결과와 다음 판정

기존 Casting A512 API12 개발 최선·B/G 미채택·T 정답ROI 조건부25/27·macroF1 0.9232954545와 원 실패·비용·동결 소스를 유지한다. 새 residual32/문맥25%의 성능을 0으로 채우거나 목표 달성으로 주장하지 않는다. 원95%/2%·원GT 위치 재현율/정밀도90%·지원유형macroF1 0.90은 같은 평가계약으로 추적하며 Surface 위치0/20은 해결 전이다. 실제 검출부터의 유형·독립 FINAL·공장 자격은 미측정이다.
