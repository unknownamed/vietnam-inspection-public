# 소유 WSL 작업의 실제 취소

`CancellableWslBubblewrapExecutor`는 기존 `WslBubblewrapExecutor`를 변경하지 않고 `OwnedCancellationScope`에 연결한다. 생성과 import는 프로세스를 시작하지 않는다. planner·codegen·runtime 세 역할이 같은 신뢰된 scope/controller에 연결된 뒤에만 작업을 예약할 수 있다.

`execute`는 Linux 자원을 시작하기 전에 request/manifest의 실제 wire SHA를 가진 lease를 예약한다. 기존 provider가 생성한 UUID의 immediate-child 작업 폴더와 `receipt.json`을 `_prepare_plan`에서 검증하고 scope에 바인딩한다. 초기 receipt의 UUID·cwd·request/manifest·provider configuration과 이후 plan SHA를 대조한 뒤 취소 콜백을 등록한다. 동시에 한 provider가 두 작업을 소유하지 않는다.

기존 `wslpath` 보조 프로세스는 candidate namespace 밖에서 실행되며 시작 전 Event 확인만으로 실행 중 취소를 보장할 수 없었다. 이 래퍼는 runtime의 `_linux_path`를 순수 경로 변환으로 대체하고 `_wsl` helper 실행을 금지한다. 부모가 서비스 graph를 시작하기 전에 `observe_wsl_path_mapping`을 명시적으로 호출하여 두 read-only `wslpath` 명령의 완료 결과와 setup 코드 SHA를 기록한다. 해당 파일을 부모가 SHA로 고정한 `WslPathMapping` authority로 등록해야 한다. 실제 Windows drive root와 probe 경로가 관측한 Linux 경로와 맞아야 하며 다른 drive·상대 경로·`..`·symlink/reparse 경로를 거절한다. authority가 없거나 변하면 readiness가 false이고 자원 예약 전에 실패한다. 이 매핑은 부모의 경로 계산 권한이며 sandbox가 drive 전체를 mount할 권한이 아니다. sandbox mount는 기존과 같이 정확한 source/input/asset과 소유 output뿐이다.

취소 콜백은 검증된 현재 소유 폴더의 `cancel.request`에 정확한 작은 표식만 쓴다. 이 경로는 candidate sandbox에 mount되지 않고 기존 Linux supervisor만 읽는다. 콜백은 WSL 종료를 기다리지 않으며 `wsl.exe`를 죽이거나 Linux PID/PGID를 추측하여 신호를 보내지 않는다. 취소가 준비와 Popen 사이에 들어오면 이미 등록된 표식이 supervisor에 전달된다. Event 자체는 정리 증거가 아니다.

실행이 반환하거나 예외가 난 뒤에만 lease를 마친다. 기존 provider의 `verify_cleanup_receipt`로 실제 namespace handshake, 고정 바이너리/worker/plan, Linux 소유 UID/PID/start/PGID, 서로 다른 PID namespace, namespace/process 잔여0과 payload 정리를 재검증한다. 마지막 callback과 payload 삭제가 경합하면 이 래퍼가 만든 정확한 표식만 제거하고 receipt 외 파일이 없는지도 확인한다. 검증이 unknown/false이면 성공 outcome을 그대로 반환하지 않고 ProviderFailure로 중단한다. 원래 provider의 실패·취소 예외는 보존한다.

취소가 Linux payload 시작 전에 발생하여 실제 namespace receipt가 없다면 cleanup을 임의 true로 만들지 않는다. lease는 unknown으로 남고 scope의 재시작 보호가 동작한다. 이런 상태의 복구는 실제 소유 자원 부재를 확인하는 별도 신뢰된 감사가 필요하다. 지난 UUID나 다른 provider의 receipt 경로를 현재 작업으로 채택하지 않는다.

`tests/test_cancellable_wsl.py`는 예약/콜백 경합, 과거 UUID 불변, 잘못된 namespace 증거, 경로 변경, 늦은 표식, 중복 시작과 매핑 authority를 합성 fixture로 검사한다. `MNC_WSL_CANCEL_TEST=1`을 명시한 실행에서는 실제 Ubuntu-24.04의 C drive 매핑을 read-only setup으로 관측한 뒤, 모델 없는 infinite-sleep Python 후보를 실제 WSL/bubblewrap namespace에 실행한다. runtime 경로 helper를 시작하지 않고 소유 표식으로 취소하여 namespace와 process 잔여0 및 최종 scope receipt를 확인한다. 2026-10-16의 해당 검사14개는 모두 통과했다. 결과는 `qa-output/os-isolation/cancellation-verification.xml`에 있다. 실제 AI/ML·GPU·SSH는 이 검증에 사용하지 않았다. 이 실제 경계 시험의 controller graph는 명시적 fixture이며 production 전체 planner/codegen graph 연결의 증거와는 구분한다.
