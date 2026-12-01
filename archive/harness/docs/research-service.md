# API와 자율 개발 루프의 소유 수명주기

`ResearchService`는 같은 `ResearchController`와 `ResearchLoop`를 연결하여 API 시작 요청이 실제 회차를 진행하게 한다. 생성자·앱 생성·준비 상태 조회는 worker나 AI·모델·GPU·SSH 작업을 시작하지 않는다. 기본 `create_app()`에는 서비스와 실행 제공자가 없으며 실행은 보류다.

신뢰된 앱 조립 코드만 이미 승인된 controller/loop와 취소 어댑터를 등록한다. HTTP에서 실행 권한, 제공자, 명령, 파일 경로나 취소 콜백을 등록할 수 없다. API의 `start`/`resume`은 서버의 기존 권한을 켜지 않는다. 실행 정책·loop·planner·runner·필수 preflight와 취소 연결이 준비되지 않았으면 AI 호출 전에 거절한다.

## 등록

```python
service = ResearchService(
    assembled.controller,
    assembled.loop,
    cancellation=trusted_owned_cancellation,
    readiness=assembled.readiness,
    join_timeout_seconds=5,
)
app = create_app(
    execution_policy=assembled.execution_policy,
    research_service=service,
)
```

위의 `trusted_owned_cancellation`은 실제 실행 제공자들이 소유한 자원을 정리하는 별도 신뢰 어댑터다. 기본으로 만들거나 준비됐다고 가정하지 않는다. planner의 AI transport부터 runner의 코드 작성·검증·학습·평가 등 중첩 자원을 모두 포함해야 한다. `CancellationBoundary`, controller의 동일 객체, 제공자 지문, 순수한 준비 검사, 회차 바인딩, 비차단 취소 요청과 제한 시간 안에 읽을 수 있는 `CancellationReceipt`가 필요하다. 합성 fixture의 등록은 실제 모델 취소 증거가 아니다.

`request_cancel(run_id, reason)`는 실제 private Job·프로세스 그룹·격리 제공자·transport의 소유 핸들에 취소를 전달한다. 무한 대기하는 AI 호출이 끝날 때까지 기다리는 함수를 이 인터페이스에 연결하면 안 된다. `cleanup_receipt`는 정확한 run ID, 근거 ref, 정리 상태와 잔여 수량을 반환한다. True에는 잔여 0의 근거가 있어야 한다. 값을 모르거나 다른 회차의 영수증이면 결측으로 취급한다.

Python `Event`는 제공자 호출 사이의 협력 중단이다. 실행 중인 모델·네트워크 호출이나 Python thread를 강제로 종료하는 기능이 아니다. 이 서비스는 Python thread를 임의로 죽이지 않는다. 실제 자원 취소가 연결되지 않으면 준비 상태를 `research_cancellation_not_connected`로 유지하고 실행을 시작하지 않는다.

## 실행과 중복 방지

`POST /api/research/control`은 `start`, `resume`, `pause`, `cancel`만 받는다. 시작은 단 하나의 이름 있는 non-daemon worker에서 기존 `loop.run()`을 호출한다. 같은 실행 중의 중복 시작은 같은 run ID를 반환하고 추가 회차를 만들지 않는다.

기존 `research.sqlite3`에 서비스 소유 lease·PID·run ID·상태·취소 영수증과 서비스 이벤트를 별도 표로 기록한다. 기존 실험·계획·usage ledger와 controller lease는 보존한다. 다른 서비스 인스턴스나 프로세스가 소유한 lease는 빼앗지 않는다. 재시작 후 남은 lease, 안전 보류나 불명확한 비용·정리는 `research_reconciliation_required`로 막으며, 장부를 지우거나 준비된 계획을 다시 생성하지 않는다. 기존 신뢰된 제공자에서 비용·정리와 중단 상태를 조정한 뒤 복구해야 한다. HTTP 자동 복구·lease 강탈 경로는 없다.

`pause`와 `cancel`은 먼저 controller의 중단 상태와 stop Event를 기록하고 신뢰 어댑터에 실제 취소를 요청한다. 이후 제한 시간 동안 worker 종료를 기다리고 정리 영수증을 대조한다. 일시 중단 중 완성된 준비 계획은 기존 controller 계약대로 보존하여 재개할 때 다시 계획하지 않는다. 이미 사용한 토큰·실패·완료 평가를 되돌리지 않는다.

취소 요청 실패, join 시간 초과, 불명확한 정리는 지속 안전 보류다. 살아 있는 worker는 non-daemon 상태로 계속 추적하며 고아 daemon으로 버리지 않는다. 서비스 완료나 정리 성공으로 보고하지 않고 재시작도 허용하지 않는다. 신뢰 어댑터가 선언한 취소 계약을 어겨 호출 자체가 멈추는 경우 Python만으로 안전하게 강제 종료할 수 없으므로 그 어댑터는 운영 연결 자격이 없다.

## 앱 종료와 화면

FastAPI lifespan 종료는 같은 취소·join·영수증 검사를 호출한다. 정리를 확인하지 못하면 종료 검사가 예외를 반환하며 완료로 위장하지 않는다. 서비스의 `cleanup_verified=True`는 소유 worker가 더 이상 살아 있지 않을 때만 상태 API에 노출한다.

한국어·베트남어 개발 화면의 개선 시작·재개·일시 중단·실행 취소는 같은 API를 사용한다. 실행 ID, 기존 단계·실험·비용과 service 상태를 함께 표시한다. 제공자가 준비되지 않았으면 시작 버튼은 비활성이다. 중단 요청 중에는 정리 중으로 표시하며, 실행이 살아 있고 개발 화면이 보일 때만 상태를 갱신한다. 운영 사진 검사 흐름은 별도로 유지한다.

## 검증 범위

`tests/test_research_service.py`는 실제로 차단되는 소유 fixture 제공자를 worker thread에서 호출한다. API 시작, 중복 요청, 제공자 취소, 일시 중단·재개, 앱 종료, 다른 서비스의 lease, 재시작 후 안전 보류, 정리 결측과 bounded join 실패를 검사한다. 계획 중의 중단은 준비된 계획과 사용량을 보존한 채 재개되는 것도 확인한다. 모든 fixture는 표준 라이브러리이며 AI·모델·GPU·SSH를 호출하지 않는다.

`tools/check-ui.mjs`는 외부 네트워크 없이 기존 API bridge로 한국어·베트남어 버튼과 모바일 배치를 확인한다. 이 구현 검증은 실제 AI transport와 ML 실행 제공자의 운영 취소 어댑터가 연결됐다는 증거로 확대하지 않는다.
