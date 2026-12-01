# 등록된 자기 Popen 회수와 부재 검증

`lab_owned_worker_reap_guard.py`는 동결된 baae guardian의 별도 수정 버전이다. 알려진 자기 main worker가 kernel snapshot 도중 종료한 경우, 아직 회수되지 않은 자기 Popen만 회수한 뒤 원래의 엄격한 부재 검증을 다시 수행한다. CPU·RAM·swap·OOM·lease·압력 중단·소유·프로세스 그룹 종료·최종 외부 감사 정책은 유지한다.

등록은 기존 worker handshake가 UID·시작 키·cwd·PGID·cgroup을 검증한 뒤 이뤄진다. 회수는 그 동일한 Popen 객체, PID와 시작 키, 기존 guardian의 키, PPID가 guardian인 상태 `Z`, 같은 cgroup이 모두 확인된 경우의 `wait(timeout=0)`뿐이다. 일반 PID에 대한 waitpid, 임의 PID 채택, 신호 전송은 추가하지 않는다. 살아 있는 worker, 다른 자식의 zombie, 불명확한 PID, 권한 실패, 재사용된 키는 기존처럼 실패한다.

회수 자체를 정리 완료로 바꾸지 않는다. 회수 뒤 cgroup 부재와 `/proc` 부재를 각각 두 번 새로 확인하고, guardian identity와 나머지 모든 kernel control을 다시 읽어야 한다. `main_popen_reap_events`는 실제 상태·키·Popen 반환값과 이후 부재 확인 횟수를 남긴다. unknown-first snapshot의 identity key는 계속 null이며, 이미 handshake로 알고 있던 main key를 새로 추정한 키로 표시하지 않는다.

실제 이전 진단 `00000000-0000-4000-8000-70b8cba054cd`는 동기화된 자기 main Popen의 `Z` 상태와 PPID·키, finally의 실제 exit23 회수를 확인했다. 원래 검사 `00000000-0000-4000-8000-6d081fcb6e20`의 원인을 입증한 기록은 아니다. 이전 cleanupFalse와 별도의 두 번 quiescence 증거도 유지한다.

결정적인 작은 검증을 위해 `lab_owned_worker_reap_fixture_guard.py`만 고정 fixture marker hook을 하나 갖는다. 수정 helper·정책·정리 함수는 운영 수정 소스와 AST가 같다. 부모 `run-lab-worker-reap-validation.py`가 두 소스 SHA와 이 동일성을 접속 전에 확인한다. **운영 수정 guardian에는 marker나 .6초 진단 지연이 없다.** fixture는 기존 동결된 작은 worker를 그대로 사용한다.

부모는 실제 Popen 회수 분기·두 차례 부재·guardian 정리와 후속 두 번의 unit/proc/NVML quiescence가 모두 검증돼야 검증 pointer를 게시한다. metadata 수집 뒤 최신 감사가 실패하면 첫 실제 cleanup을 보존하되 검증 성공은 게시하지 않는다. 기본 호출은 실행하지 않는다.

```powershell
.venv/Scripts/python.exe tools/run-lab-worker-reap-validation.py --execute
```

이 작은 분기의 실제 검증은 모델·runtime 대용량 검사·학습·GPU 실행을 대신하지 않는다. 작성자는 실제 SSH·모델·GPU 작업을 실행하지 않았다.
