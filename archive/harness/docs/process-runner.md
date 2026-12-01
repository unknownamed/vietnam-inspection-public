# 로컬 CPU worker 실행 경계

현재 실제 실행 보류는 유지한다. 이 모듈은 실행 경계 코드이며 기본값으로 자식을 만들지 않는다. 구현 검사는 Python 표준 라이브러리로 작성한 명시적 시험 worker만 사용했다. 실제 모델, torch 로드, 실자료 평가, GPU, 연구실 서버는 실행하지 않았다.

## 공개 인터페이스

```python
CpuWorkerExecutor(
    runtime_root: Path,
    python_executable: Path | None = None,  # 기본: 현재 sys.executable
    *,
    execution_enabled: bool = False,
    timeout_seconds: float = 180,
    memory_limit_mb: int = 8192,
    max_output_bytes: int = 2 * 1024 * 1024,
    worker_module: str = "mnc_harness.adapters.rtdetr_worker",
    module_search_paths: tuple[Path, ...] = (),
    max_cpu_threads: int = 4,
)
```

`executor(request: dict, manifest: dict) -> dict` 형식이다. 모델별 결과 스키마 검증은 어댑터가 담당한다. 실행 오류는 원본 로그를 포함하지 않는 `WorkerExecutionError`로 전달한다. `code`는 고정 오류 코드이며 `receipt_path`는 영수증 경로다. 최근 호출의 경로는 `executor.last_receipt_path`에서도 확인한다.

worker 모듈과 모듈 검색 경로는 개발자 생성자 주입점이다. HTTP 요청, 업로드 파일, 모델 출력으로 이 값을 정하면 안 된다. 명령은 shell 없이 고정된 Python 실행 파일과 인자 배열로 구성한다. worker 인자는 `-B -m 모듈 --request 경로 --manifest 경로 --output 경로`다.

## 소유와 종료

Windows 10 이상에서만 지원한다. 다른 운영체제는 자식 생성 없이 거부한다. Windows에서는 익명 private Job 객체를 먼저 만든다. `PROC_THREAD_ATTRIBUTE_JOB_LIST`로 프로세스 생성 순간부터 Job에 배정하고 `CREATE_SUSPENDED`로 정지한다. Job 소속, 부모와 같은 Windows 소유 SID, 생성 FILETIME을 확인한 뒤 주 스레드를 재개한다. 이 방식은 생성과 사후 배정 사이에 부모가 종료되는 공백을 없앤다. [Microsoft 프로세스 속성 문서](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute)

Job에는 `KILL_ON_JOB_CLOSE`, 프로세스별 메모리 상한, Job 합산 메모리 상한을 설정한다. breakaway 플래그는 허용하지 않는다. 성공, 비정상 종료, 시간 초과, Python 중단 모두 해당 private Job만 종료하고 Job의 `ActiveProcesses == 0`을 확인한다. 정리를 확인하지 못하면 성공 결과를 반환하지 않는다. 타인의 PID를 검색하거나 종료하는 로직은 없다. [Microsoft Job 객체 문서](https://learn.microsoft.com/en-US/windows/win32/procthread/job-objects), [활성 프로세스 계수](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information)

각 호출은 `runtime_root/UUID`를 새로 만들고 이를 작업 디렉터리로 사용한다. 영수증에는 소유 증거, 실행 상태, 입력·출력 SHA-256, 고정 오류 코드, 자원 상한과 정리 결과를 기록한다. 입력·출력 본문은 기록하지 않는다. 자손 종료 확인 후 UUID 경로의 소유 범위를 다시 검증하여 입력·출력, 복사 소스, 캐시와 임시 파일을 지우고 `receipt.json`만 보존한다. 정리 실패는 별도 오류다. Windows 디렉터리 junction의 대상 내용은 삭제하지 않는다. [Python `rmtree` 문서](https://docs.python.org/3/library/shutil.html#shutil.rmtree)

## 환경과 한계

CUDA 가시성은 `-1`로 고정하고 Python bytecode 생성을 막는다. OMP/MKL/OpenBLAS/NumExpr/VECLIB 스레드 환경값은 기본 4다. 라이브러리가 이 값을 지켜야 하며 OS 전체의 CPU 사용률 상한을 의미하지 않는다. 모델 worker는 추가로 CPU 장치와 torch 스레드 수를 검증한다.

부모 환경에서 운영체제 실행에 필요한 항목만 넘긴다. API 키, 서버 자격 증명, 사용자 PYTHONPATH, proxy 환경은 상속하지 않는다. Hugging Face offline 환경과 독립 캐시 경로를 사용한다. offline 환경은 네트워크 방화벽을 대신하지 않는다.

stdout/stderr는 NUL로 보내며 수집하지 않는다. 결과 JSON은 파일 크기를 감시하고 제한 길이만 읽는다. JSON 객체 이외의 결과, 비유한 숫자, 비정상 UTF-8, 과대 결과를 거부한다. 호출 입력에는 자격 증명이 필요하지 않으며 명백한 password/API-key/token 필드는 저장 전에 거부한다.

계획 worker가 남긴 `usage-checkpoint.json`은 정리 전에 최대 4 KiB로 검사한다. 입력·출력과 선택적인 캐시·추론 집계 네 필드의 정수·범위만 허용하고 영수증에 보존한다. 없는 보조 값은 `null`이다. 원문·추론 내용·임의 필드는 보존하지 않는다. 새 실행을 시작할 때 최근 영수증 참조를 비워 파일 생성 실패에 이전 비용이 다시 붙지 않게 한다. 호출 경계는 별도로 요청·구성 해시와 호출 식별자도 대조한다.

이 경계는 검토된 로컬 worker의 자원과 종료를 관리한다. 악성 코드의 파일 접근, 네트워크 접근 또는 WMI 등 별도 프로세스 생성 경로를 격리하는 보안 sandbox는 아니다. 연구실 실행 정책을 구현하거나 허가하지도 않는다.
