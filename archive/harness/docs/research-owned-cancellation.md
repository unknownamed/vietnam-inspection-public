# 연구 개발 경로의 실제 자원 취소

`mnc_harness/research_cancellation.py`와 `cancellable_process_runner.py`는 기존 실행기와 서비스 파일을 바꾸지 않는 신뢰된 어댑터다. import와 생성은 AI·모델·하네스·연구실 작업을 시작하지 않는다. HTTP 요청이나 AI가 작성한 코드에서 어댑터를 등록할 수 없으며, 기존 실행 허용 플래그도 그대로 필요하다.

부모가 `OwnedCancellationScope(audit_root)` 하나를 만들고, planner·codegen 역할 각각에 `CancellableCpuWorkerExecutor(..., cancellation_scope=scope, cancellation_role=...)`를 주입한다. 두 `CodexCliTransport`는 해당 실행기를 `executor=`로 받아야 한다. runtime에는 같은 scope의 `CancellableWslBubblewrapExecutor`와 부모가 SHA로 고정한 `WslPathMapping`을 주입한다. 후보 runtime의 validator/evaluator와 필요한 trainer는 같은 `CandidateCpuRuntime`의 원래 bound method여야 한다. builder는 `CodexCandidateBuilder`, proposal resolver는 같은 `CodexPlanningProvider.resolve`여야 한다. graph를 완성한 뒤 `scope.bind_controller(controller)`를 한 번 호출하고 `ResearchService(..., cancellation=scope)`에 연결한다.

production readiness는 이 정확한 graph와 세 역할의 등록, runtime의 실제 매핑 readiness, 객체·콜백·실행기 설정 불변을 모두 요구한다. 임의 callable, 다른 transport, 취소가 연결되지 않은 nested 실행기, 변경된 graph는 준비 완료가 아니다. subclass나 같은 실행기에 바꿔 끼운 transport도 자동 신뢰하지 않는다. `explicit_fixture=True`는 모델 없는 시험 전용이며 production 연결 증거로 사용하지 않는다. 이 구현이 기존 앱에 production graph를 자동 연결하지는 않는다.

각 실행기는 OS 자원 생성 전에 request/manifest SHA를 가진 lease를 예약한다. 실제 UUID immediate-child 디렉터리와 정확한 `receipt.json`을 연결한 뒤 취소 콜백을 등록한다. 취소 Event는 자원 입장을 먼저 닫는다. OS 생성과 경합한 취소는 늦게 등록된 콜백에도 전달되고, 실행기는 시작 경계에서 다시 검사한다. 이전 자원이 같은 실행 안에서 정리 미확인/실패로 끝났어도 새 단계를 시작할 수 없다. 새 service run도 이전 자원 정리가 확인되기 전에는 허용되지 않으며, 이미 사용한 run ID와 지난 영수증을 재사용하지 않는다.

Windows 콜백은 실행기가 만든 이름 없는 private Job 핸들에만 `TerminateJobObject`를 요청한다. PID 검색·전역 프로세스 종료를 하지 않고, 콜백에서 종료를 기다리거나 핸들을 닫지 않는다. 실제 실행 스레드가 Job의 active process0을 확인하고 핸들과 payload를 정리한 뒤 최종 영수증을 남긴다. 프로세스는 생성 때 Job에 속하고 일시 정지 상태이므로 시작 도중 취소되면 worker 코드를 resume하지 않는다. 기본 CPU 실행기의 환경·출력 상한·타임아웃·usage checkpoint·보호된 payload 삭제 계약을 유지한다.

WSL은 검증된 현재 UUID의 sandbox 밖 표식만 사용하고, Linux supervisor가 자신의 namespace를 내린다. runtime의 `wslpath` helper는 시작하지 않는다. parent가 서비스 시작 전에 완료한 read-only 경로 관측을 SHA로 고정한 매핑을 사용한다. 상세 계약과 실제 WSL 시험 증거는 [cancellable-wsl.md](cancellable-wsl.md)에 있다.

Event, 취소 요청 전달, worker 스레드 종료만으로 정리 성공을 만들지 않는다. Windows는 실제 request/manifest·UUID·cwd·Job·소유 SID·시작 시각·잔여0·payload 영수증을 다시 검증한다. WSL은 기존 namespace 영수증 검증기를 사용한다. 검증이 없거나 변조되면 내부 결측 상태를 유지하고 성공 outcome도 반환하지 않는다. 취소 전 OS 시작이 실패해 완전한 OS 영수증이 없는 경우에도 보수적으로 hold하며, 별도 신뢰된 감사 없이 다음 작업을 재개하지 않는다. 이 scope는 임의 감사나 실험 이력 초기화 기능을 제공하지 않는다.

최종 scope 증거는 `audit_root/<service_run_id>.json`이며 자원별 원본 receipt 경로·SHA·request/manifest SHA·완료 상태와 과거 run 이력을 남긴다. `cleanup_verified=True`일 때만 `remaining_owned_resources=0`을 보고한다. 불명확한 수를0으로 치환하지 않는다. 이 내부 상태를 작업자 화면의 신뢰도0%로 전달하지 않는다.

2026-10-16에 아래 명시적 stdlib fixture 검사51개가 모두 통과했다. 실제 Windows private Job의 parent·descendant 종료, 일시 정지 생성 경합, 실제 `ResearchService.stop('cancel')`의 planner 프로세스 취소, 실제 Ubuntu WSL namespace 취소를 포함한다. AI·모델·GPU·SSH는 호출하지 않았다. production 전체 graph 검사는 객체 연결만 검사하는 fixture이며 실제 AI 호출이나 실제 개발 작업의 성공을 주장하지 않는다.

```powershell
$env:MNC_WSL_CANCEL_TEST='1'
.\.venv\Scripts\python.exe -B -m pytest -q tests/test_research_cancellation.py tests/test_cancellable_process_runner.py tests/test_cancellable_wsl.py tests/test_research_service.py
Remove-Item Env:\MNC_WSL_CANCEL_TEST
```
