# 고정 CUDA runtime의 metadata 완료와 directory 권한 정리

이 경로는 package import 없이 56개 wheel의 완료 영수증과 설치된 site를 확인한다. 원본 설치기·모델·분할을 수정하거나 wheel을 다시 다운로드하지 않는다. 실제 원격 실행·자원 감시·외부 사후 정리는 상위 실행기가 담당한다. 이 구현 작업에서는 SSH·Linux ML import·CUDA·모델 실행을 하지 않았다.

기존 설치 시도 `00000000-0000-4000-8000-216fd883ec40`와 `00000000-0000-4000-8000-0b04bc99090f`는 보호 조건 위반으로 우리 작업부터 중단됐다. 두 번째도 같은 무제한 hash 경로로 재시도하지 않는다. 8 GiB memcg 안에서 page cache reclaim이 압력을 높였다는 설명은 아직 가설이다. 종료 뒤 own unit의 MemoryPeak가 보존되지 않아 실제 원인으로 확정하지 않는다. 새 도구는 자기 cgroup의 `memory.current`, `memory.peak`, `memory.stat`, `memory.events`, `memory.pressure`를 시작·약 1초 간격·종료에 private job의 `runtime-memory-samples.jsonl`로 남긴다. 읽을 수 없는 항목은 결측으로 보존한다. 감시 thread나 상주 프로세스를 만들지 않는다.

`tools/complete-lab-runtime-recovery.py`는 exact root `/tmp/mnc-harness-1015/environments/cuda-cp310-v1`에만 적용한다. 부모가 공식 wheel archive SHA와 고정 설치기의 `wheel_plan`으로 독립 생성한 `recovery-plan.json`의 외부 SHA를 요구한다. 현재 계획 `dc206f9f19cd02c8be2dcb9619e9e2004db968b501f8ca4e23d80f4052ccd8ba`는 56개 plan, 21,218개 파일, 7,294,966,618 bytes와 두 실패 보고서 SHA를 포함한다. 원격에서 archive 4.17 GB를 재해시하지 않는다. 모든 완료 receipt가 부모 plan과 정확히 일치해야 하며, site 전체 목록·실제 UID·mode·크기·SHA·링크 및 hardlink 부재를 검증한 뒤 metadata만 원자적으로 게시한다.

원래 `owner.json`의 `source_sha256`는 설치 출처인 `dfeb0eb638df85326dd4e6b2cb37ea93ac81f5b63c59418d8554076068931316`으로 남긴다. 새 audit·manifest·`completion-result.json`에는 별도 `completion_provenance`로 실제 completion source, 고정 permission helper, 부모 plan SHA, 새 job ID와 이전 실패 보고서 SHA를 넣는다. `source_sha256` 호환 필드는 원래 설치 출처이며 실제 새 실행 코드는 `completion_source_sha256`로 구분한다. 이전 progress·owner·attempt·완료 receipt를 지우거나 덮어쓰지 않는다. payload는 변경하지 않으며 package/model/GPU 미실행 상태를 유지한다.

실행은 새 UUID의 CPU guard 안에서 최대 4코어·RAM 8 GiB·nice 19·idle I/O·기존 PSI 0.5 및 짧은 lease를 유지하고 900초로 한정한다. 자기 파일 fd만 sequential/advisory DONTNEED로 처리하며 실제 bytes 기준 최대 64 MiB/s로 읽는다. 새 source를 기존 설치기로 위장하지 않는다. 고정 source dependency `lab-runtime-prepare.py`와 `finalize-lab-runtime-permissions.py`도 같은 private job에 복사해 읽기 pin에 포함한다. 로컬 파일 경로나 자격증명을 계획에 추가하지 않는다.

```text
--execute
--plan <job>/recovery-plan.json
--plan-sha256 <부모 계획의 실제 SHA>
--lock <job>/runtime.lock.json
--lock-sha256 <원래 lock SHA>
--source-sha256 <실제 completion source SHA>
--python-sha256 <고정 CPython SHA>
--installer-source <job>/lab-runtime-prepare.py
```

마지막 인자는 생략하면 같은 job의 고정 basename을 사용한다. 성공한 job의 `runtime-result.json`은 `metadata_tree_prepared_or_reverified`와 실제 manifest·audit·tree SHA를 반환한다. runtime root의 `completion-result.json`은 명시적 상태 `metadata_tree_recovered_from_completed_receipts`를 쓴다. 둘 다 package/model/GPU flag는 false, `gpu_ready`는 결측이다. metadata 게시 도중 중단되어 다른 bytes가 이미 남아 있으면 보존하고 거절한다. 모든 중간 단계에서 자동 재개할 수 있다고 주장하지 않는다.

`tools/finalize-lab-runtime-permissions.py`는 성공한 설치·복구 결과와 외부 cleanup을 확인한 다음 새 CPU guard job으로 실행한다. 부모의 canonical `LinuxRuntimeRegistration` JSON과 실제 SHA를 받고, 원래 완료 상태 또는 고정 manifest에 묶인 recovery 출처를 확인한다. `.prepare.lock`을 독점한 상태에서 전체 tree를 먼저 검증하고, 해당 site의 소유 directory 0700/0750/0755/0775만 fd 신원을 확인해 0700으로 좁힌다. 0775는 실제 서버 umask `0002`로 생긴 것으로, private root·상위 경로의 0700과 원래 owner pin을 확인한 경우에만 사전 검증에서 허용한다. 최종 runtime verifier는 계속 0700만 허용한다. payload 파일·manifest의 파일 mode·owner·split·모델은 변경하지 않는다. world 쓰기 권한·외부 UID·링크·unknown 파일·추가 directory·불일치 hash는 변경 전에 거절한다. 변경 후 전체 tree를 다시 검증한다.

실제 복구 시도 `00000000-0000-4000-8000-fa8afede7684`는 scan 전에 기존 빈 `.prepare.lock`의 0664를 거절하고 정리됐다. root가 읽어 확인한 lock은 UID 1015·nlink 1·0 bytes였고, site는 0700 directory 1,828개와 0775 64개였다. 새 helper는 정확히 이 고정 lock에 대해 private 상위 경로·외부 pin과 일치하는 원래 owner JSON을 먼저 확인하고, `O_NOFOLLOW` fd로 열어 독점 nonblocking flock을 획득한 뒤 fd/path/owner를 다시 확인한다. 원래 0600/0644/0664인 소유 empty regular file만 `fchmod(0600)`하며, 다른 크기·hardlink·UID·world writable·실행 mode는 거절한다. 내용은 쓰지 않는다. `control_mode_change`에 전·후 mode와 독점 lock·소유 pin을 directory 변경과 별도로 기록한다. busy flock이면 chmod하지 않는다. 원래 실패 보고서와 0e/e0c 소스 snapshot은 보존한다.

```text
--execute
--registration <job>/runtime-registration.json
--registration-sha256 <실제 JSON SHA>
--source-sha256 <고정 permission helper SHA>
--python-sha256 <고정 CPython SHA>
```

성공한 `permissions-result.json`과 root의 `permissions-finalization-receipt.json`은 전·후 directory mode 수, 변경 목록·수, 전·후 전체 검증, 원본 pin과 helper source·I/O 정책을 보존한다. root receipt를 원자적으로 새로 만들고 같은 pin의 이전 성공 증거는 덮어쓰지 않는다. 중단의 변경 수는 확인된 하한으로 표시한다. 이 도구도 OS readonly sandbox가 아니며 소유자 파일을 immutable하게 만들지 않는다. 이후 GPU guard의 strict directory 0700 검증을 완화하지 않는다.

로컬 검증은 아래 185개를 통과했다. 실제 파일 bytes/hash·hardlink·NTFS reparse point를 사용하고 Linux 전용 UID/mode/ctime·fchmod·cgroup 표본은 명시적인 synthetic fixture로 검사한다. busy flock·FD 신원·원래 owner·empty lock·umask 0002 directory 정리와 최종 strict 0700 유지도 검사한다. 실제 Linux 권한 변경과 import·CUDA 성공은 상위 실행기의 별도 실제 결과를 요구한다.

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts= tests/test_lab_runtime_registration.py tests/test_lab_guard.py tests/test_lab_runtime_prepare.py -q
```
