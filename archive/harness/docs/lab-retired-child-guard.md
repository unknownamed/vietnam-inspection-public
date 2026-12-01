# 종료된 자식 프로세스의 명시적 확인

새 `lab_retired_child_guard.py`는 진단 guardian `ae83e1c8577204f9d986ca3b234e0a66ea8ae9e2a9a68d8b17aeedacd12c6a4f`의 별도 버전이다. 기존 소스와 실패 기록은 수정하지 않는다. 실제 작은 진단 `00000000-0000-4000-8000-a4e4909d12b9`은 `live_kernel_read → read_cgroup_evidence → read_identity`에서 `FileNotFoundError`를 기록했고 정리는 확인됐다. 이것은 해당 진단의 읽기 사이 종료를 보여준다. 앞선 CPU 복구 `365ea3d3`의 원인은 여전히 확정하지 않았다.

새 동작은 `FileNotFoundError`와 `ProcessLookupError`에만 적용한다. 같은 guardian의 UID·시작 시각·cwd·cgroup을 유지한 상태에서 새로운 cgroup 목록에서 PID가 없고 `/proc/PID` 디렉터리도 없는지 각각 두 번 확인한다. 처음부터 키를 읽을 수 없었던 PID는 `kernel_observed_retired_pid`, `identity_key=None`으로 남긴다. UID·시작 시각을 만들어 넣거나 해당 PID를 신호 대상으로 삼지 않는다. 실제 읽었던 키는 모두 보존한다.

확인 뒤에는 메모리·swap·OOM·affinity·nice와 남은 모든 구성원의 신원을 다시 읽는다. 한 PID를 처리하는 동안 원래 목록의 다른 PID가 빠졌다면 그 PID도 별도로 확인한다. 재조회 중 종료 처리했던 PID가 다시 나타나거나 기존 키가 달라지면 실패한다. 살아 있는 PID, cwd만 없는 좀비, 다른 UID, 권한 오류, 파싱 오류, 기타 OS 오류는 종료 확인으로 처리하지 않는다. 재조회는 최대 네 번·기존 snapshot 유효 시간 안으로 제한한다. 상세 기록은 마지막 64개, 보존하는 PID와 실제 키는 각각 최대 4096개이며 초과하면 중단한다.

원본의 `GuardPolicy`, admission·pressure 판정, lease, own-PGID 신호, 런타임 검증, systemd 제한과 정리 판정 함수는 AST가 같다. 변경은 `CgroupEvidence`의 추가 기록 필드, cgroup 읽기·두 번째 신원 읽기의 확인 절차, 제한된 진단 기록이다. 비교 시각은 재조회가 끝난 현재 시각을 사용한다. 새 증거를 미래 시각으로 오판하지 않으며 유효 시간 기준은 그대로다.

작은 검증 명령의 기본 호출은 아무 작업도 하지 않는다. 검토된 실제 부모 명령은 다음과 같다.

```powershell
.venv/Scripts/python.exe tools/run-lab-cgroup-exit-race-v2.py --execute
```

고정 worker는 12초·최대 120회, 회당 자기 `/usr/bin/true` 자식 네 개를 회수하고 자기 unit만 조회한다. CPU 4개 affinity·nice19, RAM 8GiB·swap0·OOM1000, 호스트 RAM 여유 32GiB, 작업 한도 30초, lease 5초를 사용한다. 모델·GPU 컨텍스트·체크포인트·대용량 runtime 스캔은 없다. 실제 접속과 실행은 부모가 담당한다.

`validate_success(report, *, guard, expected_parent_sha256)`는 파일이나 네트워크를 읽지 않는 순수 검증 함수다. 호출자가 소스와 실제 원본 보고서 SHA를 별도로 고정해야 한다. 검증은 정확한 소스·명령·정책, 실제 admission 재계산, 시작·진행·정리 커널 기록, 원문 guardian/worker 결과의 SHA, 고정 작업 전체 완료, 적어도 한 번의 실제 종료 처리, 신선한 typed proc/NVML 정리와 SSH 닫힘을 요구한다. 종료 처리 0회인 깨끗한 실행은 관찰로 보존하지만 분기 검증 성공으로 승격하지 않는다.

성공 시 `qa-output/lab-cgroup-exit-race-v2/success.json`은 완전한 원본 보고서와 `original_report_path`, `original_report_sha256`을 보존한다. 이 증거는 자식 종료 처리와 자원 정리의 실행 근거이며, 학습·체크포인트·runtime 복구 증거는 아니다. `training_qualification_allowed=False`, 원래 CPU 실패 원인 확정도 `False`를 유지한다. 작성자는 SSH·ML·GPU 실행을 하지 않았다.
