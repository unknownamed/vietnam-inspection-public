# 연구실 GPU 공유 보호 프로필

이 경로는 기존 GPU 3(`GPU-00000000-0000-4000-8000-10eaa1d94080`)에서 동시 사용을 위한 새 보호 프로필이다. 타인 프로세스가 있다는 이유만으로 사용 불가로 판정하지 않는다. NVML per-process SM `NOT_FOUND`는 결측으로 유지한다. 타인 작업 종료·우선순위 변경·GPU 재설정은 제공하지 않는다.

현재 동결 단위는 `profiles/dfine-shared-quiescent-v1/mnc_harness/lab_training_guard_v5.py`, `mnc_harness/lab_gpu_quiescence_v2.py`, `mnc_harness/adapters/dfine_lab_quiescent_worker_v2.py`다. 기존 동결 guardian, A5, 실행 보고서, 네 번의 원래 학습 시도와 모든 복구 비용은 보존한다.

보호 조건은 CPU 4개, RAM 8 GiB, 호스트 여유 32 GiB, PSI full avg10 ≤0.5, 학습 allocator 12,000 MiB·메모리 fraction 0.25·context 여유 1,024 MiB·물리 GPU 여유 16 GiB다. fraction은 연산 사용률 제한이 아니다. UID·시작 시각·PGID·cwd·cgroup·커널 제한·짧은 SSH lease와 실제 최대 0.5초 간격의 guardian 관측을 유지한다. 확인 불가나 제한 초과 시 우리 작업부터 정리한다.

학습 중 전체 GPU 사용률만으로 타인 활동을 추정하지 않는다. 작업자는 자체 CUDA context를 synchronize하고 ACK를 완성된 private 파일로 원자 게시한다. matching release 전에는 새 작업을 제출하지 않는다. guardian은 1.1초의 이전 GPU 표본 정착 구간 후, 2.1초 이상 연속 quiet 관측을 수집한다. 관측 간격은 최대 0.5초다. quiet 때 선택 GPU 사용률이 10% 또는 시작 기준+5%를 초과하거나, 선택 GPU의 새 타인 identity·64 MiB 메모리 증가·여유 부족·결측이 있으면 우리 작업을 중단한다. 다른 GPU의 타인 변화는 선택 GPU 경합으로 간주하지 않지만 호스트 상태와 우리 프로세스의 잘못된 GPU 사용은 계속 검사한다.

첫 CUDA import 이후 quiet, 첫 학습 작업 전 quiet, 이후 microbatch/forward/backward 경계에서 최대 4초 경과 시 quiet를 요구한다. 3초는 경계 도달 여유이며, 하나의 긴 커널을 선점하는 장치가 아니다. 초기화는 별도 최대 300초로 기록한다. 초기 모델 구성·상태 읽기·CUDA copy에 4초 상한을 보장한다고 주장하지 않는다.

원래 A5 `train`, forward, loss, optimizer, save/restore와 RNG 코드는 유지한다. `_to_cpu` 최상위 호출은 같은 원함수·인자·반환값을 위임하며 학습 시작 후 capture 전 새 quiet를 받는다. 실제 capture 시간은 별도 기록한다. CPU 상태 capture 후의 순수 payload 게시·해시·prune 구간만 최대 180초 CPU maintenance로 분류한다. 이 구간도 모든 자원·소유 검사와 선택 GPU quiet 기준을 유지하며, 다음 학습 작업은 다시 quiet를 통과한다.

CPU 프로토콜 실증은 실제 Linux UID/start/PGID와 파일 ACK/release·정리를 검증했지만 CUDA drain이나 학습 자격은 제공하지 않는다. 별도 보호 GPU 산술 warmup의 실제 drain·세 quiet window·환경 전후 해시·정리 검증을 거친 뒤에만 새 TRAIN 등록을 닫을 수 있다. warmup 역시 모델 성능이나 공장 배포 자격이 아니다.

이어받는 학습 상태는 기존 run `00000000-0000-4000-8000-9b15371571e9`의 CPU 검증된 450 updates / 7,130 exposures / epoch 7, index 144다. 새 프로필은 이전 SM 결측을 해결했다고 기록하지 않고, aggregate quiet 관측 방법으로 보호 계약이 바뀌었음을 명시한다. 새로운 미확인 중단을 무조건 반복하지 않는다.

첫 실제 GPU warmup은 FP32 산술·세 quiet window·환경 전후 해시를 통과했지만, 작업자 종료 직후의 소유 확인에서 실패하여 전체 자격은 부여하지 않았다. 원보고서 `655f2940…`의 cleanup false는 그대로 보존하며, 별도 두 차례 외부 종료 감사 `69fe0565…`와 구분한다. 당시 guardian 진단에는 거부한 후보 PID가 없으므로 주 실패의 정확한 PID 원인을 확정하지 않는다.

새 `profiles/dfine-shared-quiescent-v2`는 등록된 자체 Popen의 Z/종료를 wait(0)로 확인한 뒤에만 짧은 cgroup 재관측을 허용한다. PID가 여전히 목록에 있는 동안은 성공으로 처리하지 않으며 실제 proc·cgroup 부재가 각각 두 번 필요하다. 알 수 없는 PID, 살아 있는 PID, 재사용, 권한 오류는 계속 거부한다. 종료 대상 확인 중 자체 Popen이 끝난 경우 다시 poll/wait하고 신호를 보내지 않는다. 15개 새 순수 검사와 기존 31개 reaping 검사가 통과했으며, 이 코드 검사는 실제 새 GPU 실행 자격을 대신하지 않는다.

두 번째 실제 warmup(`7c6374cc…`)도 산술·세 quiet window·환경 전후 해시는 통과했으나, `lab_retired_member_still_live`로 전체 검증에 실패했다. 해당 소스 분기는 `/proc`와 process key가 존재했고 exact-main reaper가 None을 반환했음을 뜻한다. 후보 PID가 기록되지 않아 자체 main의 비-Z 종료 구간인지 다른 일시적 cgroup 멤버인지 구분할 수 없다. cleanup의 재-poll도 완료를 확인하지 못했으므로 원래 cleanup false가 올바른 결측 보존이다. 별도 외부 종료 감사 `f3b01612…`는 원래 보고서를 덮어쓰지 않는다.

읽기 전용 `mnc_harness/lab_terminal_diagnostics.py`는 향후 명시적으로 검토한 CPU 진단 경계에서 PID·PPID·state·key·PGID·자체 cwd 읽기 가능 여부·cgroup 일치와 멤버 여부·저장된 Popen returncode를 남기기 위한 소스다. poll/wait/signal을 호출하지 않아 관측 대상을 먼저 reap하지 않으며, 진단을 retirement나 학습 자격으로 사용하지 않는다. synthetic proc 검사 9개만 수행했고 동결 guardian에는 연결하지 않았다. 추가 LAB 실행은 등록하지 않았다. 현재 후속 학습 backend 선택과 실제 Windows 450→451 검증은 루트가 별도로 소유한다.
