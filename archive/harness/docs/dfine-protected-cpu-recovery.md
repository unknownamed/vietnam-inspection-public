# 중단된 학습 체크포인트의 보호 CPU 검증

`00000000-0000-4000-8000-5b95028fe82a`은 호스트 메모리 압력으로 중단됐다. 원본 보고서 `577cd779…`의 `not_verified`, 정리 미확인 상태와 553.0417819023132초 비용은 그대로 보존한다. 별도 읽기 전용 메타데이터 감사 `9d756575…`는 50회 업데이트·800회 노출·`epoch=0,index=800`의 durable sidecar를 확인했지만 체크포인트 본문 SHA나 전체 런타임 재검증을 대신하지 않는다.

새 부모는 기본 실행하지 않는다. 실제 실행은 다음 고정 명령으로 요청한다.

```text
.venv/Scripts/python.exe tools/run-lab-dfine-training-recovery.py --execute
```

고정 CPU guardian `3a7e2ba6…`이 900초, lease TTL 15초, CPU 최대 4개, RAM 8GiB, swap 0, nice 19, OOM score 1000을 적용한다. 호스트 여유 메모리 32GiB와 메모리 PSI full avg10 ≤0.5를 유지하고, 경합·lease EOF·시간 초과 시 우리 작업부터 종료한다. GPU/모델/패키지 코드를 실행하거나 체크포인트를 역직렬화하지 않는다.

검증 helper는 독립 부모 계획 `5aebed5f…`를 원본 보고서와 메타데이터 감사의 실제 바이트로 다시 구성한다. 부모가 등록한 198개 원본 소스 핀, 21,218개 파일·7,294,966,618바이트의 런타임 전체를 정확한 인벤토리와 SHA로 검증한다. 전체 런타임 검증은 체크포인트 SHA 계산 전후 각각 수행한다. 읽기는 64MiB/s 이하이며 소유 파일 FD에 SEQUENTIAL/DONTNEED를 적용한다. Python은 `/usr/bin/python3.10`의 root UID·쓰기 권한·단일 링크·NOFOLLOW FD·실제 SHA를 별도로 확인한다. private UID 1015 파일 검사를 root 소유 Python에 적용하지 않는다.

체크포인트 본문은 sidecar가 선언한 `00ccc636…`와 실제 전체 바이트 SHA가 일치해야 한다. sidecar 실제 1,286바이트·SHA `d6152005…`, private 소유·0600·단일 링크·FD 정체성, 50/800 cursor 및 정확한 FP32 메타데이터도 일치해야 한다. 모든 파일과 원본 상태는 읽기 전용이다. 장부의 남은 `active_job_id=dd7713…`는 정확한 한 개의 종료된 원본 실패 행일 때만 허용하며 부모는 이를 지우거나 갱신하지 않는다.

성공 조건은 단순한 bool이나 메타데이터가 아니다. 실제 exit 0, 고정 소스·정책·프로세스 소유 증거, unit 비활성·cgroup 비움·소유 프로세스 부재·완전한 실제 NVML 관측, SSH 종료와 같은 boot에서 이전 압력 중단 이후 최소 60초가 지난 신선한 자원 관측을 함께 검증한다. 아티팩트 읽기나 자원 재승인에 실패해도 이미 확인한 외부 정리 증거를 지우지 않는다.

출력 계약:

- 원본 CPU 보고서: `qa-output/dfine-training-recovery/<CPU-UUID>.json`.
- 성공 포인터: 같은 디렉터리의 `success.json`. 전체 원본 CPU 보고서와 `original_report_path`, 원본 CPU 보고서 바이트의 `original_report_sha256`을 보존한다.
- 서버의 같은 CPU UUID 디렉터리: 동일한 canonical 본문의 `recovery-runtime-receipt.json`, `recovery-runtime-result.json`.
- 부모 `post_exit_audit`: `recovery_runtime_result`, `recovery_runtime_receipt`, `recovery_runtime_receipt_sha256`, `recovery_runtime_receipt_raw_base64`.
- 공유 검증기: `validate_cpu_report(report, *, guard, expected_helper_sha256, expected_contract_sha256, expected_parent_sha256)`는 모든 증거를 다시 확인한 뒤 실제 게시 영수증 본문을 반환한다.

이 영수증은 중단 당시의 체크포인트·런타임 무결성 및 별도 CPU 작업 정리를 증명한다. 원본 중단 작업을 정상 완료나 정상 일시정지로 바꾸지 않는다. 새 학습 컨트롤러가 동일 장부·binding과 비용을 보존하며 추가 admission을 수행해야만 정확한 체크포인트로 재개할 수 있다. 성능·회사 실사용·FINAL 검증 결과는 생성하지 않는다.

소스 동결과 로컬 검사 기록은 `qa-output/dfine-training-recovery-contract.json`에 있다. 34개 로컬 검사와 독립 리뷰가 통과했다. 실제 연구실 실행은 이 소스 검증 기록에 포함하지 않는다.
