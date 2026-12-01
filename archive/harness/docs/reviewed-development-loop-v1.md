# 검토된 개발 작업의 연속·병렬 실행 연결 v1

이 사이드에서 추가한 코드다. 메인의 현재 실험·기존 유한 연결·동결 소스·예약·Git 상태는 변경하지 않았다. 이 문서의 제어 실행 검증을 실제 7B 연속 학습이나 전체 자율 개발 완료로 해석하지 않는다.

## 추가한 연결

`mnc_harness/reviewed_development_loop_v1.py`의 `ReviewedDevelopmentLoop`가 기존 `reviewed_phase_handoff_v1.run_phases`를 호출한다. 검토·고정된 배치가 종료되면 정확한 영수증을 준비 함수에 전달하고, 다음 준비 작업을 같은 호출에서 시작한다. 배치당 최대 8개 작업·동시 최대 4개다. 학습 횟수와 GPU 수를 늘리기 위한 작업을 생성하지 않는다.

독립 작업은 자원별 **합산 예약**으로 배치한다. 로컬 CPU·RAM과 연구실 RAM·GPU별 VRAM·IO를 서로 다른 키로 둔다. 연구실 GPU가 준비되지 않아도 로컬 작업은 실행할 수 있다. 실행 중 보호·소유 관측이 끊기거나 합산 예산이 부족해지면 기존 실행기에 STOP을 전달하고, 영수증으로 정리를 확인할 때까지 해당 예약을 해제하지 않는다. 기존 실행기의 실제 UID/시작 시각/cwd/PGID/cgroup 감시·자식 정리는 그대로 필요하다.

세션 소유 파일과 작업 내용 식별자·checkpoint 재개 위치의 영구 claim으로 중복을 막는다. 이름을 바꿔 재시도하거나 claim을 삭제하여 재개하지 않는다. 실패·중단·부분 결과의 재사용과 새 tail의 자격은 기존 실행기가 검증한다. 이 연결이 원 영수증을 수정하거나 기존 체크포인트를 덮어쓰지 않는다.

준비 함수는 입력 revision 또는 완료 영수증이 바뀔 때만 호출된다. 새 입력이 없는 빈 큐에서 같은 계획 호출·검증을 계속 반복하지 않는다. 미준비 항목에는 구체적인 누락 입력과 최소 조치를 기록한다. `idle_seconds=None`이면 STOP 또는 새 revision까지 관측 대기를 유지할 수 있다. 배치 수 예산은 명시해야 하며 정상 ML의 wall cutoff를 뜻하지 않는다.

## 메인에서 연결할 최소 포트

다음 예시는 인터페이스 설명이며 그 자체로 실제 ML을 시작하지 않는다.

```python
from mnc_harness.reviewed_development_loop_v1 import ReviewedDevelopmentLoop

loop = ReviewedDevelopmentLoop(
    session_directory,
    prepare=prepare_next_reviewed_work,
    observe=observe_current_aggregate_resources_and_exact_project_owners,
    revision=current_input_revision,
    port_source_pins=reviewed_application_source_pins,
    claim_root=shared_project_claim_directory,
    side_conversation=False,  # 메인 실행기에만 적용. 이 사이드는 True다.
    supported_agent_profiles=actually_supported_profiles,
)
result = loop.run(max_batches=4, idle_seconds=None)
```

- `prepare(completed)`는 `Prepared`와 `ReviewedWork`를 반환한다. 기존 분석/planning/coding/검증 경로를 여기에 연결한다. 새 레시피는 한 변경·유한 예산·같은 평가·채택/중단 기준·정확한 TRAIN/REF/CAL/DEV를 결과 전에 고정해야 한다. 검증되지 않은 생성 코드를 반환하지 않는다.
- 각 작업의 `readiness()`는 **기존 프로젝트 소유 원장**에서 이미 실행 중이거나 완료된 작업인지 확인해야 한다. 이 새 연결의 claim만으로 과거 전체 실행 원장까지 확인했다고 간주하지 않는다. 다른 실행자가 같은 작업을 시작하지 못하도록 기존 소유 claim과 이어야 한다.
- `execute(stop)`는 검토된 기존 owned runner를 호출한다. 자연 종료→source-post/소유 정리→동일 GT 채점→결정/기록을 작업 또는 의존 단계로 등록한다. 위험/STOP은 기존 runner의 정확한 우리 작업 중단 경로로 전달한다.
- `qualification`은 실행 경계·검증·데이터 역할·정확한 소스/입력 핀·자원 요구·영수증 계약을 실제 검토 결과로 고정한 파일이다. 플래그를 임의로 True로 쓴 파일만으로 검토를 대체하면 안 된다.
- `observe(reserved)`의 `safe_total`은 **우리 활성 예약을 포함하여 허용할 수 있는 총 세션 예산**이다. 최신 여유+실측 우리 점유에서 예비량/타인 경합을 제외해 산출한다. 단순 free RAM을 넘겨 기존 사용량을 두 번 차감하지 않는다. 입장 관측은 5초 이내여야 하며 기존 연구실 in-flight guard를 대체하지 않는다.
- 새 본체 적응은 고정 본체 대조군과 비교한다. 관련 TRAIN 확대와 무라벨 산업 사진 적응을 같은 다운스트림/원 평가로 비교하되 평가/CAL/TEST를 무라벨이라며 학습에 넣지 않는다. 작은 head 실험만으로 본체의 상한을 단정하지 않는다.

메인의 기존 실험을 새 연결 검증용으로 재실행하지 않는다. 현재 새 7B 계산이 준비되지 않았다면 정확한 TRAIN/새 레시피/실행기 바인딩을 먼저 준비하고, 그 동안 독립 제품 작업을 유지한다. 아직 준비되지 않은 실험을 자원 부족으로 보고하지 않는다.

## 보조 에이전트 설정도 호출 경로에서 강제

`mnc_harness/development_agent_policy_v1.py`가 기존 `.codex/config.toml`·프로필을 읽는다. `select_agent()`는 상태/조회 low, 구현/일반 검사 medium, 학습·평가 계약/누수/자원 보호/비단순 오류 high, 구체적인 미해결 근거가 있는 경우만 ultra를 선택한다. 단순 문서 쓰기는 읽기 전용 explorer에 쓰기를 시키지 않고 명시적 low 설정을 사용한다.

`ReviewedWork.helper_selection`, `helper_message`, `execute_helper(stop, settings)`를 연결하면 오케스트레이터가 실제 호출 인자를 전달한다. 지원되는 고정 프로필을 선택하거나 명시적 model/effort를 전달하고 `fork_turns='none'`으로 전체 이력의 강도 상속을 막는다. `helpers.slots`는 현재 실제 가용 슬롯에서 예약해야 한다. 실제 provider의 `turn_context.model/reasoning_effort` 관측이 일치해야 완료를 인정한다. 요청 인자만 있고 실제 관측이 없으면 미확인으로 보존하고 진행을 차단한다.

기본 `side_conversation=True`에서는 보조 에이전트 실행을 거부한다. 이 사이드에서 새 에이전트는 만들지 않았다. 검사 모델 DINOv3-7B의 정밀도·학습 정책을 바꾸는 설정이 아니다.

## 실제 검증 범위

`tools/verify-reviewed-development-loop-v1.py --execute`로 기존 완료 결과/보존 최선 설정을 읽는 **private Windows Job 두 개**를 실행했다. 둘의 실제 시간 겹침은 약 0.078초이며, 각각 종료·잔여 0 뒤 다음 준비 요청 생성용 세 번째 owned Job이 메인 턴·예약 없이 자동 실행됐다. 실제 증거는 `qa-output/reviewed-development-loop-v1/00000000-0000-4000-8000-152f25aadb64/Root-control-integration-v1.json`에 있다. 새 7B forward·optimizer·에이전트·연구실 연결은 모두 0이다. 이 검증은 변경 없을 때 반복할 필요가 없다.

집중 검사는 자동 후속 시작, 실제 병렬 제어, 합산 RAM에 따른 직렬화, 로컬/연구실 독립 입장, 중복 차단, STOP/보호 실패, 소스 변경, 정리 미확인, 빈 큐 재계획 방지, 작업별 에이전트 설정 및 실제 설정 확인을 다룬다.

**현재 남은 연결:** 이 클래스에 메인의 새 실험 준비 함수·기존 ML 실행기·프로젝트 공통 소유/자원 포트를 바인딩해야 한다. 현재 코드는 상주 7B 학습 서비스를 자동 시작하지 않았다. 실제 새 ML→평가→오류 분석→다음 새 ML의 영수증이 나오기 전까지 전체 독립 개발 순환 완료라고 보고하지 않는다. 메인은 이 코드를 재사용하거나 필요한 수정은 새 버전에서 적용할 수 있다.
