# 고정 학습·DEV 일정과 개발 화면 연결

`reviewed_lab_bridge_v2.py`와 `run-reviewed-lab-stage-v2.py`는 기존 bridge
7586…와 wrapper 4bab…를 보존한 별도 버전이다. TRAIN V5 146227…,
guardian ca1b7…, DEV V3 50a6f…의 검토된 고정 프로파일만 사용한다.
사용자·HTTP·모델 출력이 실행 명령, 경로, 학습 분할이나 임계값을 바꿀 수 없다.

이 연결은 **같은 TRAIN run의 연속 실행 → latest 체크포인트로 전체 고정 DEV
175장 검증** 일정이다. 정상 시간 경계와 확인된 자원 중단의 대기·CPU 재검증·후속
chunk는 기존 TRAIN V5 부모가 담당한다. 40 epoch가 성능 최선이라는 주장은 없다.
이 버전은 목표 미달 후 새 후보를 생성·수정하고 다시 학습하는 전체 자율 개선 경로를
구현했다고 표시하지 않는다. 별도의 named epoch 비교 경로와 혼합하지 않는다.

## 보존된 실제 기록

run `00000000-0000-4000-8000-9b15371571e9`와 원래 ledger identity를 유지한다.
원래 chunk 0의 553.0417819023132초, 실패 raw SHA 577cd…와 cleanup 결측을
그대로 읽는다. 검증된 별도 CPU 이관 b261…의 63회 업데이트·998개 노출을 읽고,
과거의 stale 50-update sidecar를 재개 근거로 사용하지 않는다.

`observe_training()`은 로컬 원시 보고서·ledger의 SHA와 동일 run/행/비용을 확인하는
읽기 전용 조회다. 체크포인트 payload를 읽거나 모델, SSH, GPU를 시작하지 않는다.
활성 TRAIN UUID나 보호 CPU UUID가 있으면 readiness가 계획기 호출·새 worker보다
먼저 닫힌다. 외부에서 이미 실행 중인 부모를 채택하거나 중단하지 않는다.

학습 완료 기록도 `classify_chunk`, 실제 커널/프로세스/NVML cleanup, SSH 종료,
DEV 부모의 trained-checkpoint 검증을 모두 통과해야 한다. 이미 검증된 완료 TRAIN은
다시 실행하지 않는다. DEV는 실제 7개 배치와 전체 175장, 원시 예측·고정 scorer 결과를
재검증한 뒤에만 공통 clean157 `common_top5` counts를 기존 연구 컨트롤러에 전달한다.
이 노출 DEV는 FINAL, 배포 승인 또는 공장 전체 검증이 아니다.

GPU 보고서뿐 아니라 모든 보존된 자원 복구 CPU 보고서도 원래 고정 CPU validator로
다시 검증한다. 실제 성공 또는 독립적으로 검증된 known-pressure cleanup만 허용한다.
활성·미확인 UUID, 변조된 raw bytes, unknown cleanup은 hold다. 로컬 Windows Job
종료나 subprocess 종료 코드만으로 원격 정리를 승인하지 않는다.

## 연결 지점

```python
from mnc_harness.reviewed_lab_bridge_v2 import create_reviewed_lab_development_app

# 읽기 전용 개발 API/UI. 서비스·AI·SSH·모델을 시작하지 않는다.
app = create_reviewed_lab_development_app(application_data_root)
```

기존 `create_app(research_controller=...)`에
`create_reviewed_lab_status_controller(...)`를 주입할 수도 있다. 기존
`/api/research/status`에 `reviewed_lab_pipeline` 필드가 추가되며 기존 필드는 유지된다.

검토된 일정의 실행은 application code에서 `create_reviewed_lab_continuation(...)`
으로 실제 `ResearchController`·`ResearchLoop`·`ResearchService`·취소 scope를 조립하고,
명시적인 `ExecutionPolicy(research_enabled=True, lab_enabled=True)`와 함께
`create_reviewed_lab_development_app(..., research=bundle, execution_policy=policy)`에
주입한다. 생성은 실행하지 않으며, HTTP가 권한을 높이거나 recipe를 등록할 수 없다.
현재 활성 학습을 이 graph로 자동 채택하지 않는다.

`RegisteredContinuationPlanner`는 서버에 선언된 고정 일정 intent를 반환하는 순수
dispatcher다. AI 모델·계획 transport를 호출하지 않는다. 정수 필드만 받는 기존
controller에는 알려진 deterministic dispatch 비적용 값을 0으로 전달하지만,
별도의 AI 계획기 토큰·금액은 `None`과 `not_applicable_fixed_continuation`으로 보존한다.
실제 Codex 계획기를 연결하는 별도 factory도 유지하며, 그 transport의 결측 사용량을
0으로 바꾸지 않는다. 어떤 factory도 이번 구현·검사에서 실제 AI를 호출하지 않았다.

## 화면·비용·취소

개발 화면은 하네스 등록 회차와 실제 학습 기록을 분리한다. 동일 run, 종료된 학습 시간,
검증된 이관 시간, 마지막 검증된 업데이트·노출을 한국어·베트남어로 표시한다. 활성
작업 시간은 종료 전 결측이며, GPU kernel 시간과 관측하지 않은 금액도 결측이다.
자원 workflow의 subtotal은 원래 GPU 중단 시간을 포함하므로 기존 학습 시간과 다시
더하지 않는다. `stage_contract`에 부모/guardian SHA, 고정 DEV 수·공통 cap·역할을 보존한다.

실행 stage는 private Windows Job과 작은 요청 SHA 결합 마커로 소유한다. 취소는 기존
부모의 main-thread SIGINT/finally로 lease와 감사를 닫는다. 로컬 강제 정리가 필요해도
원격 정리가 입증되지 않으면 `None`과 다음 실행 hold를 유지한다. 외부 활성 학습의
pause/cancel 버튼을 이 bridge가 활성화하지 않는다.

순수 및 명시적 로컬 fixture 통합 검사 106개가 통과했다. 여기에는 새 bridge 48개,
고정 service TRAIN→DEV·중복 차단·API 투영·원래 비용 보존·CPU typed receipt 검증,
네트워크 없는 실제 로컬 Job/shim fixture가 포함된다. 별도 Chromium fixture의
한국어·베트남어 14항목, 기존 UI 회귀 47항목도 통과했다. 실제 GPU/SSH/AI 실행은 없다.
