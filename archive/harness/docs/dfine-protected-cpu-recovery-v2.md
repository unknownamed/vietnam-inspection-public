# 보호 CPU 복구 V2

원본 학습 `dd7713…`의 `577cd779…` 보고서·`not_verified` 상태·553.0417819023132초 비용과 원본 장부를 그대로 보존한다. V1 CPU 복구 `365ea3…`의 실패 `2ade0122…`(216.33454728126526초)와 작은 진단 `87d794c6…`(3.758082389831543초)도 새 영수증의 이력에 묶는다. 작은 진단에서 발견한 자식 종료 race가 V1 CPU 실패의 실제 원인이었다고 단정하지 않는다.

V2는 새 guardian `baae81ac…`와 작은 검증 부모 `ee97eba1…`에만 연결된다. 실제 작은 검증 `f5ea0701…`의 원시 보고서 SHA `02294750…`를 고정하고, 순수 `validate_success(report, *, guard, expected_parent_sha256)`를 **새 guardian namespace**로 다시 실행한다. 실제 검증은 종료 처리 분기 2회, 작은 worker 완료, 실제 kernel/프로세스/NVML 정리와 SSH 종료를 확인했다. 그 결과는 전체 런타임·체크포인트 검증을 대신하지 않는다.

실행은 기본적으로 하지 않는다. 검토된 부모 명령은 다음과 같다.

```text
.venv/Scripts/python.exe tools/run-lab-dfine-training-recovery-v2.py --execute
```

원본 계획 `5aebed5f…` 바이트와 원본 입력 `577cd779…`/`9d756575…`는 V1과 같다. 원본 198개 소스 핀, 전체 런타임 21,218파일·7,294,966,618바이트를 두 번 검증하고 체크포인트 전체 바이트 SHA와 실제 sidecar 1,286바이트·50회 업데이트·800회 노출·cursor 0/800·FP32 계약을 확인한다. 모델/패키지 코드를 실행하거나 체크포인트를 역직렬화하지 않는다.

CPU900초·TTL15초·CPU4개·RAM8GiB·swap0·nice19·OOM1000, 호스트 여유 RAM32GiB·메모리 PSI full avg10≤0.5를 유지한다. 읽기는 64MiB/s 이하, idle I/O와 소유 FD의 SEQUENTIAL/DONTNEED를 사용한다. 원본 파일의 private UID/권한·단일 링크·FD 정체성과 root 소유 Python의 별도 검증도 유지한다. 경합·lease EOF·시간 초과 시 우리 작업부터 중단한다.

새 helper는 자기 UUID 디렉터리에 `recovery-helper-phase.json`과 실패 시 `recovery-helper-failure.json`을 남긴다. 각각 최대 4KiB이며, 17개의 고정 단계·진행 번호·경과 시간과 예외 종류·유한 오류 코드·자기 helper 함수명/줄 번호만 기록한다. 원시 예외 메시지·환경·로컬 변수·임의 경로는 기록하지 않는다. 모르는 기존 진단 파일은 덮어쓰지 않는다.

부모는 **아티팩트 읽기 전에** 실제 기본 정리 감사를 저장한다. 진단 파일이나 최종 영수증 읽기가 실패해도 이미 확인한 기본 정리 증거를 지우지 않는다. 각 메타데이터 파일을 독립적으로 읽어 손상된 결과가 마지막 helper 단계를 숨기지 않게 한다. 성공에는 오류 없는 메타데이터 읽기, helper의 17번째 `completed` 단계, 실패 파일 부재, 메타데이터 읽기 뒤의 신선한 실제 정리 감사가 모두 필요하다. 기본 정리 관측만 남은 상태는 복구 성공으로 승격하지 않는다.

출력 계약:

- 로컬 원본 CPU 보고서: `qa-output/dfine-training-recovery-v2/<CPU-UUID>.json`.
- 성공 포인터: 같은 디렉터리의 `success.json`; 전체 원본 CPU 보고서와 `original_report_path`/원본 바이트 SHA를 보존한다.
- 원격 같은 CPU UUID 디렉터리: 동일 canonical 본문의 `recovery-runtime-receipt.json`과 `recovery-runtime-result.json`, 별도 단계/실패 파일.
- `post_exit_audit`: 기존 `recovery_runtime_*` 네 필드와 `recovery_helper_phase`, `recovery_helper_failure`, `recovery_metadata_errors`, `post_metadata_fresh_audit_verified`, 별도 `basic_post_exit_audit`.
- 공유 검증기: 기존 `validate_cpu_report`의 세 `expected_*` source 인수를 유지하며, `retirement_validator=`에 실제 고정 tiny validator 함수를 추가한다. 반환값은 실제 게시 영수증 본문이다.

소스 동결 후 30개 새 검사와 34개 V1 회귀 검사, 총 64개가 통과했고 독립 검토 및 실제 보존 자료의 로컬 preconnect 검증도 통과했다. 이 문서의 작성 작업은 SSH·ML·전체 런타임 스캔을 실행하지 않았다. 실제 전체 CPU 복구 결과는 UUID 원본 보고서와 성공 포인터로 별도 확인해야 한다. 성능·FINAL·회사 실사용 검증 결과는 생성하지 않는다.
