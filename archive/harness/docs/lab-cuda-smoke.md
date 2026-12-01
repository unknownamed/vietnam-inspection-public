# 고정 CUDA 산술 검사 클라이언트

`tools/run-lab-cuda-smoke.py`는 부모가 검토 후 실행하는 전용 SSH 클라이언트다. 기본 호출은 접속·자격증명 읽기·파일 생성을 하지 않는다. 모델·학습 데이터·임의 진입점·임의 셸 명령을 받는 CLI가 아니다. 이 구현과 fixture 검사는 SSH·GPU·Torch import를 실행하지 않았다.

## 부모의 선행 증거

`qa-output/lab-guard/runtime-preparation-success.json`은 실제 성공한 마지막 설치/복구 보고서의 복사본이다. 최초 작업 `00000000-0000-4000-8000-216fd883ec40`가 공유 압력 때문에 중단된 사실을 성공으로 바꾸지 않는다. 복사본에 `recovery_chain: [{job_id, report_sha256}, ...]`을 추가하고, 처음 작업부터 실제 성공 작업까지의 모든 원본 UUID 보고서를 순서대로 연결한다. 클라이언트는 원본 보고서 바이트 SHA와 동일한 origin installer·lock·입력·Python 핀, 각 작업의 외부 정리 성공을 검사한다. 마지막 작업만 종료 코드0·`worker_succeeded`·완전한 runtime 결과여야 한다. 등록되지 않은 새 완료 도구는 자동으로 신뢰하지 않으며 부모가 실제 검토한 파일 SHA·고정 인자 계약을 추가해야 한다.

현재 성공에 허용하는 완료 도구는 `complete-lab-runtime-recovery.py`의 SHA `6afdb04b0910e5c412c5cfe1f0df88fe06973f9f37e5b9cc0bfcd159bd3b4097`, 그 의존 finalizer는 `26febd704ffd52fa1f332d3a52a4b0efea9172387886f762c0f114eb0362a22a`다. 원본 installer `dfeb0eb6…`의 소유·입력 이력을 유지하며, 고정 recovery plan `dc206f9f…`의 완료된56개 영수증과 현재 트리를 검증한다. 이전 완료 도구 `e0c8ae2f…`/의존 `0e22693a…`는 종료 코드가0이 아니고 외부 정리가 성공한 과거 단계에만 허용한다. 이를 현재 성공 단계로 승격하면 거절한다. 계획의 최초 두 실패 이력과 이후 실제 helper 실패 이력은 각각 보존한다.

`qa-output/lab-guard/runtime-permissions-finalization.json`에는 별도 소유 CPU 작업의 실제 성공 보고서를 둔다. 필수 필드는 `scenario="finalize_runtime_permissions"`, 종료 코드0·외부 정리 성공과 `post_exit_audit.permissions_result`, `permissions_result_sha256`다. 마지막 SHA는 고정 환경의 `permissions-finalization-receipt.json` 실제 바이트 SHA다. finalizer 결과는 전체 `LinuxRuntimeRegistration`, directory mode 전체0700, payload 변경0, 전후 전체 트리 검증, 정확한 소스·Python 핀, package/model/GPU 미실행을 보여야 한다. 실패·미완료 보고서를 지우거나 초기화하지 않는다.

환경은 `/tmp/mnc-harness-1015/environments/cuda-cp310-v1` 하나, UID는1015, Python은 실제 고정 `/usr/bin/python3.10`이다. metadata 검증은 공식 Linux-target 56개 패키지·21,218개 파일·7,294,966,618바이트 계약과 연결한다. Windows 전용 두 패키지는 포함하지 않는다.

## 허용하는 실제 작업

부모 실행 명령은 다음과 같다. 선행 증거가 없으면 접속 전에 실패한다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-lab-cuda-smoke.py --execute
```

새 UUID의0700 소유 작업 디렉터리에 검토한 guardian과 `lab-cuda-smoke.py`만 복사하고 SHA를 다시 확인한다. source snapshot·최초 상태·시작/종료 시각·실제 실행 요청 여부를 로컬 QA에 먼저 남긴다. 자격증명은 기존 로컬 파일에서 메모리로만 읽으며 출력하지 않는다. 서버 공개 키 SHA를 인증 전에 검사하고 계정·비밀번호·원격 stderr·traceback을 보고서에 넣지 않는다.

guardian 핀은 `3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659`이며, 원격 설치 상태가 성공한 사실만으로 CUDA 준비 완료를 주장하지 않는다.

고정 stdlib helper는 최초부터 `-I -S -B`로 시작하고, 자기 PID의 affinity≤4·nice19·idle I/O만 적용한다. 읽는 것은 상한이 있는 manifest·audit·owner·소스/입력/Python 핀, 56개 METADATA, 권한 정리 영수증과 NVML/proc다. 7.3GB payload 전체를 보호 밖에서 스캔하지 않는다. 완료된 부모 증거와 원격 실제 바이트·버전 readback에서만 typed `LinuxRuntimeRegistration`을 만든다.

새 NVML snapshot 두 개 사이의 공유 압력·다른 작업 신원·메모리 증가를 대조하고, 기존 작업이 안정적인 후보 중 실제 free가 가장 큰 GPU UUID 하나를 선택한다. 다른 계산이 상주한다는 사실을 숨기지 않는다. guardian이 실행 직전에 다시 실제 headroom과 소유 제어를 검사하며 조건이 바뀌면 우리 작업이 먼저 종료한다. 다른 작업의 종료·우선순위 변경·GPU reset으로 자리를 만들지 않는다.

허용된 진입점은 고정된 float32 `512×512` ones 행렬 곱 하나다. 모델을 적재하거나 사진을 읽지 않는다. allocator1024 MiB·context 여유512 MiB·물리 reserve16 GiB·fraction0.025와 RAM8 GiB·swap0·4코어·nice19를 유지한다. lease TTL15초, 간격0.5초다.

전체 런타임의 전후 SHA 검증을 각각256 MiB/s 이하·cache hint·idle I/O로 수행하므로 두 pass만 최소 약54.4초가 필요하다. 부모가 승인한 전용 `shared_runtime_probe` 모드의300초 수명을 사용하며, `runtime_probe_scope="private_cuda_runtime_prepost_hash_and_512_matmul"`과 고정 runtime registration이 필요하다. 다른 모드의 상한은 바꾸지 않는다. 이 점검을 모델 추론이나 모델 성능 증거로 해석하지 않는다. 이전120초 작업에서 산술은 통과했으나 사후 전체 해시가 끝나지 않은 이력을 보존한다. 로컬 lease 채널은 수명+TTL+20초 안에서 닫으며, 이후에는 정확한 자체 unit의 정리만 감사한다. GPU 하드 메모리 분할·CPU/I/O quota 보증을 주장하지 않는다.

## 종료와 재감사

성공·실패·시간 초과·인터럽트 모두 lease 채널을 닫고 독립 사후 helper로 자기 unit 비활성, 실제 소유 cgroup, guardian PID/UID/시작 신원 부재, 자기 cwd 잔여 프로세스, 고정 소스와 새 전체 NVML/proc 결과를 읽는다. `finalize_cleanup`에는 실제 수집한 `GpuProcess` 객체들을 전달한다. 빈 GPU 목록을 만들어 정리 성공으로 바꾸지 않는다. worker 영수증·cgroup 신원·NVML이 없으면 미확인 상태를 유지하며 잔여0을 지어내지 않는다.

최종 성공에는 산술 성공, `model_loaded=False`, `training_performed=False`, 런타임 전후 트리 재검증, guardian 성공과 외부 정리 성공이 모두 필요하다. 결과는 `qa-output/lab-cuda-smoke/<UUID>.json`, 검토 source는 같은 폴더의 `<UUID>-source`에 남긴다. 실패 작업은 자동 재실행하지 않는다. 기존 작업의 정리만 다시 확인할 때는 다음 고정 경로를 사용한다.

```powershell
.\.venv\Scripts\python.exe -B tools/run-lab-cuda-smoke.py --execute --audit-only <기존 UUID>
```

이는 새 GPU 작업을 시작하지 않는다. 원래 보고서의 감사 이력을 추가로 보존하고, 새로운 NVML/proc·unit 결과로만 정리를 판정한다.

로컬 검사는 `tests/test_lab_cuda_client.py`의 순수 fixture만 사용한다. 설치 실패·정리 미확인·변조된 recovery chain·잘못된 runtime/finalizer 핀·stale/incomplete NVML·타인 메모리 증가·자기 GPU 잔여·임의 진입 인자 확대를 거절하는지 확인한다.

권한 정리의 job 결과에 publication 이후 붙는 `root_receipt_sha256`, `prior_root_receipt_preserved` 두 필드만 제거한 몸체가 원격 root receipt다. 제거 전 root SHA·strict bool·제거 후 canonical SHA를 모두 대조한다. helper 실패는 stage와 예외 종류·고정 코드·소스 줄 번호만 기록하며 원격 stderr는 저장하지 않는다. 실행 요청 전 실패도 실제 unit 부재·자체 cwd 프로세스·새 NVML로 별도 감사한다. 동일 UID의 cwd 접근 거부는 PID/UID/시작 시각과 cgroup을 두 번 읽어 현재 unit과 기록된 소유 신원 밖인 경우에만 제외하며, 다른 작업의 명령이나 환경을 읽지 않는다.
