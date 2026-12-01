# 자율 개발 연결부

실행 권한은 2026-10-16 사용자 요청으로 허용됐다. 이 문서는 초기 연결 코드와 합성 시험 범위를 설명하며, 실제 자율 개발 제공자의 연결·검증 완료를 뜻하지 않는다. 현재 실행 상태는 `qa-output/continuation-state.json`과 실제 영수증을 따른다. 호출 권한과 제공자의 준비 상태는 구분한다.

`mnc_harness.autonomy.create_autonomous_development`는 다음 구성 요소를 연결한다.

1. `CodexPlanningProvider`가 등록된 근거와 이전 개발 결과를 받아 구조화된 가설과 방법을 제안한다.
2. `CodexCandidateBuilder`가 동일한 전송 제공자를 이용해 등록된 소스의 변경 집합을 생성한다.
3. `ExperimentPipeline`의 `CandidateStore`가 독립 후보를 만들고 경로, 이전 파일 해시, 정적 문법과 내용 해시를 검증한다.
4. 후보 실행기의 `validator`가 등록된 소스·데이터·평가 계약을 확인한다.
5. 기본 필수 단계인 `trainer`가 TRAIN 입력을 사용하고, 독립 출력 디렉터리의 학습 산출물을 해시로 고정한다.
6. `evaluator`가 고정된 산출물과 전체 DEV 표본으로 결과를 제출한다. 파이프라인이 표본 ID, 예상 수량, 완료 여부, 계약과 지표 계산의 일치를 확인한다.
7. `ResearchController`가 결과와 실제 비용을 저장한다. `ResearchLoop`는 명시적으로 호출된 경우 다음 계획 주기로 이어간다.

정적 문법 검사 성공은 검사 성능의 증거가 아니다. 합성 시험에서 생성한 산출물과 지표도 실제 학습이나 제품 성능을 의미하지 않는다.

## 기본 보류와 구성 계약

팩터리는 다음 등록 객체를 받는다.

| 인수 | 고정하는 내용 |
|---|---|
| `scope: PlanningScope` | 근거·새 입력 ID, DEV 데이터, 평가 계약, 기준 구현과 전송 제공자의 지문 |
| `seed: SeedSnapshot` | 읽기 전용으로 다룰 기준 소스 디렉터리, 허용 파일과 기대 내용 해시 |
| `binding: FrozenEvaluationBinding` | 전체 DEV 표본 ID와 예상 수량, 평가 계약, TRAIN 등록 정보 |
| `transport` | 명시적으로 연결한 계획·코드 생성 제공자 |
| `candidate_runtime` | 정적 검증·TRAIN·DEV 단계의 명시적 실행 제공자 |

`scope`의 데이터·평가 지문은 `binding`과 정확히 같아야 한다. 구현 지문은 `seed.expected_fingerprint`, 전송 지문은 실제 `transport.fingerprint`와 같아야 한다. 팩터리는 허용된 기준 소스만 읽어 해시를 확인한다. 후보나 출력 경로가 기준 소스 디렉터리와 겹치면 거부한다.

후보 실행기가 구성 지문을 제공하면 복사한 평가 바인딩에 고정한다. 이미 고정된 다른 지문을 새 실행기로 덮어쓰지 않는다. 따라서 작업 ID와 DEV 결과는 실제 실행기 구성에도 연결된다. 원래 전달한 바인딩 객체는 변경하지 않는다.

기본 `ExecutionPolicy()`는 모든 실행을 끈다. `candidate_runtime.execution_enabled`는 `policy.research_enabled`와 일치해야 하며 팩터리가 이 값을 바꾸지 않는다. `inference_enabled`는 작업자 검사 화면의 별도 사진 분석 권한이다. 연구용 TRAIN·DEV 경로는 `research_enabled`를 사용한다. 연구실 정책은 지원 실행기가 없으므로 거부한다.

이미 등록된 객체를 연결하는 보류 상태의 예는 다음과 같다.

```python
from mnc_harness.autonomy import create_autonomous_development
from mnc_harness.model_port import ExecutionPolicy

development = create_autonomous_development(
    isolated_root,
    scope=registered_scope,
    seed=registered_seed,
    binding=registered_dev_binding,
    transport=paused_transport,
    candidate_runtime=paused_cpu_runtime,
    execution_policy=ExecutionPolicy(),
)
readiness = development.readiness()
assert readiness["ready"] is False
```

구성 시 기존 `ResearchController` 동작에 따라 유휴 상태의 SQLite 장부를 만든다. 계획·코드 생성·실험 디렉터리는 아직 만들지 않는다. 루프, 스레드, 서비스, 예약 작업, 이미지 읽기, 후보 import나 AI 호출은 시작하지 않는다.

`readiness()`는 파일·SQLite 접근 없이 연결 상태만 확인한다. 하위 제공자의 `readiness()`도 같은 순수 메타데이터 계약을 따라야 한다. 누락된 TRAIN 등록이나 실행 제공자, 비활성 전송 제공자, 후보 격리 경계를 사전에 검출한다. 컨트롤러도 파이프라인 준비 여부를 유료 계획 호출 전에 확인한다.

## 후보 실행의 격리 조건

`CandidateCpuRuntime`의 CPU 작업 제한과 수명 관리는 후보 코드에 대한 완전한 OS 격리를 증명하지 않는다. 실제 후보 실행에는 읽기 전용 소스·입력·자산, 허용 출력 경로, 자격 증명·네트워크·하위 프로세스 차단과 정리를 강제하는 신뢰된 외부 격리 제공자가 필요하다. 프로젝트는 그 운영 제공자를 기본 제공하지 않는다. 실행 플래그만 켜도 준비 상태는 완료되지 않는다.

`explicit_stdlib_test_boundary`는 명시적인 표준 라이브러리 합성 시험용 경계다. 실제 후보나 외부 모델을 실행할 권한으로 사용할 수 없다. 연결 팩터리도 기준 소스의 OS 파일 권한을 변경하거나 격리 승인을 만들어 내지 않는다.

## 장부, 다음 계획과 중단

계획, 코드 생성, 실험, 컨트롤러 장부는 같은 독립 작업 루트 아래에 보존된다. 컨트롤러 총비용은 계획 제공자가 보고한 입력·출력 토큰과 파이프라인이 보고한 실행 비용을 합산한다. 코드 생성 비용은 파이프라인 비용에 이미 포함되므로 다시 더하지 않는다. 캐시 입력과 추론 출력은 부분집합으로 기록하고 토큰 합계에 중복 가산하지 않는다. 알 수 없는 비용이나 확인되지 않은 정리를 0이나 성공으로 바꾸지 않는다.

다음 계획에는 이전 결과의 제한된 요약이 들어가고 전체 기록과 중복 방지 장부는 계속 보존된다. 같은 실패나 완료 작업을 이름만 바꿔 재실행하지 않는다. 작업 루트로 팩터리를 다시 구성해도 이전 비용과 완료 기록을 초기화하지 않는다.

현재 모든 새 후보의 출발점은 등록된 동일 `SeedSnapshot`이다. 이전 결과는 다음 가설에 반영되지만 이전 우수 후보를 다음 기준 소스로 자동 승격하는 증분 부모 선택은 아직 연결하지 않았다. DEV의 노출 이력과 역할도 유지하며 최종 미사용 시험으로 승격하지 않는다.

루프 실행은 호출자가 별도로 요청해야 한다. `resource_guard`는 각 주기를 시작하기 전에 확인하며 자원 보호 조건을 확인하지 못하면 우리 루프를 먼저 중지한다. 진행 중인 하위 작업의 제한·중단·정리 증명은 해당 제공자의 책임이다. 구성만으로 연구실 접속이나 GPU 사용을 허용하지 않는다.

## 합성 검증

`tests/test_autonomy.py`는 임시 소스, 가짜 전송 제공자와 명시적인 시험용 단계 제공자로 두 개발 주기를 연결한다. 후보 소스의 최상위에는 실행되면 실패하는 문장을 넣어 import 없이 연결되는 것을 확인한다. 각 주기의 소스 변경, TRAIN 산출물 고정, 전체 DEV 수량, 다음 계획에 전달된 이전 결과, 계획·코드 생성 비용과 재구성 후 기록 보존을 검사한다.

추가 검사는 기본 보류, 파일 접근 없는 준비 상태 조회, 범위·기준 해시 불일치, 실행 권한 불일치, 격리 제공자 부재와 자원 보호 중단이 유료 호출보다 먼저 적용되는지 확인한다.

```powershell
& ./.venv/Scripts/python.exe -m pytest tests/test_autonomy.py
```
