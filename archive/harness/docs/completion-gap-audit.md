# 완성형 연결에 남은 필수 간격

2026-10-16 코드·등록 문서·저장된 실행 증거만 읽어 감사했다. 모델·AI·SSH를 실행하지 않았고 원본 프로젝트와 진행 중인 비교 실행의 코드·설정은 변경하지 않았다. 현재 frozen 모델 비교가 진행 중이므로 그 결과나 최종 선정은 추정하지 않는다.

## 1. 실제 ML 후보가 OS 경계 안에서 학습·평가되는 연결

**확인:** `WslBubblewrapExecutor`와 실제 namespace·seccomp·정리 검사는 구현되어 있다. `qa-output/os-isolation/summary.json`은 41개 검사, 실제 WSL 검사 5개, synthetic fit→artifact→DEV 성공을 기록하지만 `linux_ml_ready=false`, 범위는 `local_wsl2_stdlib_boundary_only`다. `tests/test_os_isolation.py:230`의 `test_live_candidate_runtime_fit_and_parent_scoring`도 합성 후보다. `qa-output/authorized-execution.json`의 실제 R18 한 장 CPU smoke는 Windows frozen 추론이며 이 ML 학습 경로의 증거가 아니다.

**남은 구현:** `mnc_harness/os_isolation.py:84`의 제공자는 `/usr/bin/python3 -I -S`로 시작한다(`:501`). 고정 Linux ML 패키지·공유 라이브러리 환경을 읽기 전용으로 연결하고, native library 로딩·thread·임시 파일이 `candidate_worker._install_audit` 및 seccomp와 호환되는지 확인해야 한다. `CandidateCpuRuntime.readiness`(`candidate_runtime.py:228`)는 연결·설정·핀 검사이므로 ML 능력 영수증도 실제 계획 호출 전에 확인하도록 연결해야 한다. 등록된 실제 `src/algorithm.py` seed의 fit/predict를 `trainer`(`:471`)와 `evaluator`(`:532`)에 연결해야 한다.

**완료 증거:** 실제 작은 ML fit → 고정 학습 산출물 → 등록 DEV 전체 회원 평가를 같은 OS 경계에서 한 번 완료하고, 코드·환경·TRAIN/DEV 역할 지문·결과 분모·부모 평가·원본 불변·자식/namespace/임시 점유 0을 한 실행 식별자로 연결한다. 이것이 통과한 뒤 실제 Codex 계획·코드 작성부터 같은 경로까지 한 회차의 사용량과 영수증을 연결한다. 현재 `tests/test_autonomy.py:183`의 두 회차는 fake transport와 fake ML 단계이므로 실제 경로 검증을 대체하지 않는다.

## 2. 자율 루프를 실제로 시작·중단·복구하는 API·화면 수명주기

**확인:** `create_autonomous_development`(`autonomy.py:67`)는 planner→builder→pipeline→controller→loop를 조립한다. `ResearchController.control`(`research.py:277`)은 장부의 시작/중단 상태만 바꾸며, API `research_control`(`api.py:223`)도 이것만 호출한다. 실제 반복은 별도의 `ResearchLoop.run`(`research_runtime.py:27`) 호출이 필요하다. 현재 API에는 loop를 소유하는 실행 수명주기가 없고, 화면은 `refreshResearch`(`static/app.js:364`)로 상태를 조회한다. `create_baseline_app`(`integration.py:16`)의 기본 controller에는 planner/runner가 없다.

**남은 구현:** 신뢰된 앱 factory 하나가 실제 transport·seed·ML runtime·binding·동일 controller/loop를 조립하고, 중복 시작을 막는 소유 worker와 중단 신호를 관리해야 한다. API 시작은 이 worker를 깨우고 중단·서버 종료·자원 압박은 실행 중인 제공자 취소와 정리 확인까지 전달해야 한다. 재시작은 기존 장부·pending lease·안전 보류를 조정하며 실패/비용을 지우지 않아야 한다. 한국어·베트남어 개발 화면에 허용된 시작/중단, 현재 단계·실패 원인·산출물/평가 근거를 같은 실행 ID로 연결한다.

**완료 증거:** API 시작 한 번으로 실제 회차가 진행되고 중복 시작은 추가 회차를 만들지 않으며, 실행 중 일시 중단·앱 종료 후 점유가 정리되어야 한다. 앱을 다시 열면 같은 비용·결과·실패 이력이 복원되고 화면에서 각 결과의 근거를 열 수 있어야 한다. 현재의 직접 `loop.run()` 합성 테스트와 정적 화면 검사만으로 이 수명주기가 입증되지는 않는다.

## 3. recall 95%·정상 FPR 2% 목표, 보정, 최종 단일 모델의 승격 계약

**확인:** `ResearchController._best`(`research.py:244`)는 같은 데이터의 Pareto 후보를 보존한다. 목표 통과·완료·승격 규칙은 없다. `ModelRegistration.__post_init__`(`model_port.py:30`)은 `candidate` 역할만 허용하며 production 자격 구현이 없음을 명시한다. `CalibrationRegistry._check_report`(`:75`)는 외부 보정 보고서의 등록·출처를 검사하며 보정 fitting/validation 경로를 만들지는 않는다. 현 SoliDAIR manifest는 `qualified_for_final=false`, `physical_identity_verified=false`, DEV 175장 전체가 과거 선택에 노출된 상태다.

**남은 구현:** 신뢰된 목표 계약에 recall ≥0.95와 FPR ≤0.02, 고정 분모·위치 평가·제품군 범위를 등록하고 매 DEV 평가 뒤 달성 여부와 다음 개발 행동을 결정해야 한다. 임계값/epoch를 같은 노출 DEV에서 개선한 결과는 계속 개발 결과로 남긴다. 확률을 표시하려면 역할과 회원이 구분된 보정 fit/validation 및 실제 보정 변환·보고서를 연결한다. 최종 단일 모델은 별도로 보존한 자격 평가 근거와 모델·정책·보정·제품군 핀을 가진 release manifest로 선택해 검사 API/보고서에 연결한다. 기존 사용 TEST·외부 84장 진단 자료를 새 미노출 최종 시험으로 승격하지 않는다.

**완료 증거:** 목표 아래인 후보가 완료·승격되지 않고, 노출 DEV에서 목표를 넘겨도 최종 자격과 구분되는 것을 확인한다. 자격이 확인된 한 모델의 고정 가중치/정책/보정만 앱이 사용하고, 검증하지 않은 제품군은 그 범위를 유지한다. 보정 미산출은 결측으로 보존한다. 새 자격 자료가 없으면 개발 목표 성과를 보고하되 현장 성능·전 제품군 자격을 만들지 않는다.

## 후속 구현: API 수명주기 연결

`research_service.py`와 API의 명시적 서비스 주입을 추가했다. 같은 controller/loop를 소유하는 non-daemon worker, SQLite 서비스 lease, 중복 시작 방지, 실제 제공자 취소 콜백, bounded join, lifespan 종료와 지속 안전 보류를 구현했다. 한국어·베트남어 개발 화면의 시작·재개·일시 중단·취소를 같은 API에 연결했다. `tests/test_research_service.py`의 차단 fixture로 실제 API dispatch·취소·앱 종료·비용과 결과 복원을 검증했고, `tools/check-ui.mjs`는 외부 네트워크 없이 버튼·모바일 화면을 확인했다.

이제 남은 운영 연결은 실제 AI transport와 모든 ML 단계의 소유 자원을 함께 취소하는 신뢰 어댑터다. `ResearchLoop`의 Event만으로 이를 대신하지 않는다. 미연결 상태에서는 시작을 거절하므로 실제 AI/ML의 중단·정리 완료 증거는 아직 만들지 않았다. 자세한 계약은 `docs/research-service.md`에 기록했다.

## 문서 상태

`README.md`와 `docs/candidate-runtime.md`의 “외부 OS 제공자가 없다”는 설명은 현재 `os-isolation.md`와 실행 영수증보다 오래되었다. 남은 1번은 OS 경계의 부재가 아니라 **검증된 ML 환경 및 실제 학습 연결의 부재**다. 비교 실행 중인 frozen 파일은 건드리지 않고, 후속 구현과 새 영수증에 맞춰 문서를 갱신해야 한다.
