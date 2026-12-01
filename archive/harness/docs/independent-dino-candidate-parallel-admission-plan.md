# 독립 DINO 후보 병렬 실행 입장 계획

읽기 전용 소스 감사다. 활성 D-FINE, 원래 잠금·소유자·원장·환경을 변경하거나 실행·질의하지 않았다. 독립 후보는 같은 D-FINE 체크포인트의 복제 학습과 구분한다. 후보 실행은 아직 등록되지 않았다.

## 현재 막히는 경계

`run-lab-dfine-train-return-v2.py::execute()`는 원래 f0 `controller.lock`과 `runtime/patchcore-feature-smoke/.execute.lock`을 원격 청크 전체에 걸쳐 유지한다. 전자는 동일 D-FINE 진도의 단일 실행과 복귀를 보호한다. 후자는 현재 로컬 GPU 실행기들이 공통으로 사용하므로 LAB에서 학습 중이어도 기존 로컬 DINO 실행기를 그대로 끼우면 막힌다.

`dfine_backend_owner.py`의 runID·identity·latest·CAS는 동일 D-FINE 계보에 고정되어 있다. 별도 DINO를 이 레코드의 두 번째 backend로 넣거나 D-FINE 활성 소유를 지우면 안 된다. 두 원래 잠금과 이 레코드는 D-FINE 경로에 그대로 둔다.

독립 후보의 새 잠금만 만들고 공통 mutex를 생략하는 것만으로 안전한 병렬 입장이 완성되지는 않는다. 기존 직접 로컬 실행기들은 새 후보 잠금을 모르므로, LAB 실행이 끝나 잠금이 풀린 뒤 같은 로컬 GPU를 동시에 쓸 수 있다. 활성화 전에 새로 허용할 진입점들이 모두 같은 물리 장치 예약을 확인해야 한다. 이를 제공하지 못하면 병렬 GPU 실행은 계속 닫는다. 기존 동결 함수의 의미를 바꾸거나 잠금을 얻었다고 꾸미지 않는다.

## 가장 작은 새 후보 범위

Model이 고정하는 7B/L 후보별 recipe fingerprint에서 별도 runID, 독립 환경·자산 디렉터리, 체크포인트·optimizer·Python/Torch/CUDA RNG, 실패·비용 원장을 만든다. 후보 자신의 `controller.lock`은 중복 후보 실행을 막는다. 재시작은 그 후보의 실제 최신 검증 상태를 잇고 D-FINE 진도·난수·비용은 읽거나 수정하지 않는다. 원본 데이터는 읽기 전용이며 TRAIN/DEV 역할과 고정 평가를 유지한다.

최소 후속 코드는 신뢰 등록 설정 하나, 고정 후보 부모와 작업자 하나씩이면 된다. 기존 실행기를 새 모델인 것처럼 이름만 바꾸지 않는다. 장치 예약은 host+GPU UUID에 한정한 작은 소유 레코드/잠금으로 구성하고, 새로 승인되는 실행 진입점의 공통 입장 확인에만 사용한다. 스케줄러나 D-FINE 최신 진도 레코드를 대체하지 않는다. 모델·source/runtime/data/policy SHA, 역할, 실제 PID/UID 또는 SID/start, 디렉터리, 정리 결과를 연결한다. 정리가 불명확하면 후보 예약을 유지한다.

## 자원별 조건

| 실행 위치 | 필요한 조건 |
| --- | --- |
| 로컬 GPU | D-FINE이 LAB에 있다는 사실과 별개로 실제 로컬 장치를 새로 입장 검사한다. 기존 로컬 직접 실행기와의 장치 충돌 공백을 먼저 닫는다. CPU·RAM·디스크·GPU 전체 사용량을 독립 예산으로 감시하고 후보만 중단한다. |
| LAB의 다른 GPU | 활성 D-FINE의 UUID와 다른 장치만 고정한다. 선택 장치의 새 프로세스·메모리 변화·VRAM 여유를 검사하고, 공유 호스트 전체 CPU/RAM/PSI·디스크/I/O·네트워크 예산도 검사한다. D-FINE이 아직 쓸 수 있는 메모리 증가분과 호스트 여유를 후보 예산에서 침범하지 않는다. 보호 여유 악화·미확인이면 새 후보부터 중단한다. |
| 활성 D-FINE과 같은 GPU | 이번 최소 병렬 계획의 범위 밖이다. 현재 D-FINE 가디언·quiet protocol을 변경하지 않는다. |

현재 G4 자원 함수는 외부 GPU 프로세스를 선택 UUID 범위에서 비교하고 자기 cgroup에 속한 생산자의 잘못된 GPU를 엄격히 검사한다. 따라서 다른 UUID의 별도 후보가 존재한다는 사실만으로 같은 D-FINE 실행이라고 간주하지 않는다. 하지만 공유 호스트의 자원 경합은 별도 문제다. 새 후보의 예산 합계·모니터링 지연·중단 시간이 보호 조건을 만족해야 하며, 공유 메모리를 하드하게 예약했다거나 영향이 0이라고 주장하지 않는다. 타인 작업 종료·우선순위 변경·리셋은 금지한다.

가중치 다운로드·해시·캐시 구축도 자원 작업이다. 읽기/쓰기 속도·총 bytes·남은 공간·네트워크·시간 상한을 두고 학습과 분리한다. 실제 DINO peak 측정 전에는 숫자 예산을 발명하지 않는다. PatchCore의 분율이나 D-FINE의 입장 여유를 DINO의 보편 정책으로 사용하지 않는다.

## 재사용 API와 실행 권한

- 고정·검토된 모델: `process_runner._WindowsJob.start/resume/poll/cleanup`, `local_gpu_job.observe_job_members/remember_members/absence_for_all_observed`를 소유·전체 자식·정리에 재사용할 수 있다. `_WindowsJob` 자체는 임의 후보 코드를 격리하는 보안 샌드박스가 아니다. 실제 모델 환경·GPU allocator/전체 관측·부모 자원 감시·사전/사후 입력 무결성은 새 DINO 등록으로 필요하다.
- 생성 후보: `CandidateCpuRuntime`/`ComparisonCandidateRuntime`와 `CancellableWslBubblewrapExecutor`의 CPU 전용 namespace/seccomp/읽기 전용 입력·실제 cleanup receipt를 유지한다. `verify_cleanup_receipt`와 `OwnedCancellationScope`가 실제 정리 증거를 확인한다. 이 경로에는 임의 GPU 접근을 추가하지 않는다. GPU feature 계산이 필요하면 신뢰 고정 broker와 별도 역할·출력 핀이 먼저 필요하다.
- 평가: 기존 비교 실행의 TRAIN 학습·DEV 부모 채점·175/157 분모와 노출 이력은 재사용할 수 있지만 새 DINO 예측/헤드 정책·산출물 바인딩은 명시 등록해야 한다. 기존 cache replay를 새 사진 forward로 부르지 않는다.

## 활성화 전 남은 것

기존 접근 감사상 7B/L 가중치는 manual gate이고 계정의 승인 상태는 unknown이다. 이번 감사는 계정·약관·가중치·최신 원격 상태를 확인하지 않았다. 실제 허가 후 exact revision/file list/full SHA·라이선스·다운로드 예산을 고정하고 실제 바이트를 검증해야 한다. 현재 DINO 실행 환경·검토된 worker/head·실측 peak·등록된 독립 장치 입장·정리 증거는 없다. 7B를 로컬 12 GiB에 담을 수 있다고 가정하지 않는다. 실제 접근·환경·작은 보호 실행과 자원 측정이 검증되어야 후보 학습을 활성화한다.

현재 산출물은 이 계획과 작은 소스 핀 QA뿐이다. 후보 런처·예약 파일·새 환경을 만들거나 실제 실행을 시작하지 않았다.
