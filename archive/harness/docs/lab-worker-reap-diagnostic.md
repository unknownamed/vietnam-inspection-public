# 알려진 자기 Popen 종료 구간 진단

`lab_worker_reap_diagnostic_guard.py`는 동결된 `baae81accdf0b78eb759f2d4a3e509cf2e6fd71c872f3830702e2ddb6392e756`의 별도 진단 버전이다. CPU·메모리·swap·lease·소유·중단·정리 정책은 유지한다. 살아 있거나 zombie인 PID를 정리 완료로 받아들이지 않는다.

실제 CPU 검사 `00000000-0000-4000-8000-6d081fcb6e20`는 `lab_retired_member_still_live`를 기록했다. 거부된 PID의 상태와 부모 정보가 없으므로 그 작업의 원인은 아직 확정할 수 없다. 원래 `cleanup_verified=False` 영수증도 보존한다. 별도의 실제 두 차례 검사 `e3142f4a2fff426e7333b7524760605918c11e1018588fa3061f279eceaadc06`는 이후 자기 자원이 사라졌음을 확인한 기록이다.

새 작은 진단은 알려진 자기 main Popen을 포함한 cgroup snapshot 직후 worker가 의도적으로 exit23 하도록 맞춘다. guardian은 최대 .6초 동안 읽기만 하며 해당 Popen을 미리 poll/wait 하지 않는다. `/proc`의 상태·PPID·UID·시작 키, 기존에 등록된 main Popen과의 일치 여부만 기록한다. 명령행·환경·다른 UID의 세부 정보는 읽지 않는다. 기존 거부 경로를 유지하고, 기존 finally 정리 뒤 같은 Popen의 `wait(timeout=0)` 실제 반환값을 별도로 기록한다. 일반 PID를 waitpid하거나 신호 대상으로 채택하지 않는다.

이 진단이 입증할 수 있는 것은 **동기화된 자기 main-worker 종료 구간**이다. 원래 CPU 검사나 이전 복구 실패의 원인을 입증했다고 표시하지 않는다. 대용량 runtime·모델·체크포인트를 읽거나 GPU context를 만들지 않는다.

부모 `run-lab-worker-reap-diagnostic.py`는 실제 guardian 영수증, 고정 fixture 결과와 marker의 원문 SHA를 보존한다. metadata 수집 뒤 새로운 unit·cgroup·proc·NVML 관찰과 명시적인 자기 기록 키 부재를 두 번 확인한다. guardian의 cleanup 판정과 이 독립적인 quiescence 근거는 별도 필드이며 서로 덮어쓰지 않는다. 후속 읽기가 실패해도 첫 실제 cleanup 기록은 남고, 최신 근거가 없으면 진단 성공 pointer를 게시하지 않는다.

기본 호출은 실행하지 않는다. 부모만 검토 후 다음 고정 명령을 실행할 수 있다.

```powershell
.venv/Scripts/python.exe tools/run-lab-worker-reap-diagnostic.py --execute
```

결과는 `qa-output/lab-worker-reap-diagnostic/<UUID>.json`과 해당 source snapshot에 남는다. `success.json`은 실제 fixture 분기·소유 Popen reap·두 번의 독립 quiescence가 검증된 경우만 원래 raw report SHA와 함께 게시한다. 어떤 결과도 TRAIN 재개·fit·성능·공장 검증의 허가 근거가 아니다.
