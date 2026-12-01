# 검증 결과를 다음 개발 계획에 전달

`development_feedback.py`는 기존 계획 제공자에 실제 비교 관측을 전달하는 읽기 전용 연결이다. 새 연구 루프나 실행기는 만들지 않는다. 기존 `autonomy.py`의 계획 → 후보 코드 작성 → 정적 검증 → 격리 TRAIN → DEV → 다음 계획 구조, 비용·실패 원장과 소유 기반 취소 경로를 유지한다.

등록 입력은 고정 DEVv3 또는 named DEVv4의 완료 원장과 결과 파일의 절대 경로·원시 SHA다. `verified_feedback()`는 정확한 부모·scorer·목표 검사·데이터·cohort 소스를 확인하고, 보존된 7개 batch를 기존 `ConcreteDfineExecutionVerifier`와 c1 scorer로 재검증한다. 실제 kernel/NVML/종료/입력·모델·runtime 근거가 없거나 재계산 결과가 저장된 원시 결과와 다르면 근거를 만들지 않는다. 모델을 호출하거나 `main()`, 원장 reserve/save, SSH를 실행하지 않는다.

`planning_scope_with_feedback(base_scope, registration)`는 검증 뒤 8KiB 이하의 `PlanningReference`를 추가한다. 기존 `CodexPlanningProvider._request()`의 등록 근거 구역에 바로 전달된다. 전체 보고서·raw logits·사진·정답을 prompt에 복사하지 않는다. 관측은 다음 세 보기로 분리한다.

- 전체 DEV175, 원래 정책: 양성 53 / 정상 122 / 정답 영역 93.
- clean157, 원래 정책: 양성 35 / 정상 122 / 정답 영역 59.
- clean157, 공통 5영역: 동일한 clean157 분모의 별도 비교 진단.

각 보기는 고정 `check_development_targets`의 불량 검출률 95%·정상 오탐률 2% 평가, 정확한 counts, 미검출·오탐·미검출 영역과 출처 클래스별 검출 관측을 담는다. clean 보기만 통과하고 전체 175장에서 미달하면 전체 미달이 그대로 남는다. 원인은 관측으로 확정하지 않는다. 노출된 DEV를 보정 데이터·미사용 FINAL·회사 제품군 검증으로 바꾸지 않으며 미산출 confidence는 `null`이다.

이 reference는 새 개발 controller의 초기 등록 근거다. 실행 중인 planner의 scope를 바꾸거나 이전 계획 원장을 새 scope로 재해석하지 않는다. 같은 근거의 중복 등록과 기존 feedback scope의 교체를 거부한다. 이후 같은 등록에서 수행한 실험의 지표·실패·방법은 기존 `ResearchController._planning_context()`가 bounded history로 전달한다. 새로운 full 비교 실행기가 연결되기 전에는 이 부분을 자율 재학습 완료로 표현할 수 없다.

`candidate_comparison_readiness()`는 같은 data/계약·seed·runtime 등록을 확인한다. 현재 범용 `CandidateCpuRuntime`의 평가는 DEV175이며 clean157/common5 비교 실행기가 등록되지 않았으므로 준비 상태는 닫혀 있다. 고정 TRAIN→DEV 연속 실행을 새 코드의 자율 개선으로 표시하지 않는다. deterministic 근거 투영에는 `no_token_meter_applicable` 출처를 기록하고, 실제 planner token meter는 기존 transport 영수증에서만 기록한다. 모르는 사용량은 `null`이다.

검사는 실제 고정 scorer와 명시적인 모의 실행 증명, 작은 보존 파일만 사용한다. 원시 결과를 일관되게 재해시한 위조, copied cleanup boolean, 미완료·자원/엔진 보류, 모델·cohort·평가 계약 불일치를 거부한다. 연구실·AI·GPU 실행은 하지 않았다. 현재 고정 실제 DEV 결과가 아직 없으므로 공개 결과나 성능 통과를 새로 등록하지 않는다.
