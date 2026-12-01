# 로컬 feature smoke V3: private Job 전체 구성원

V3는 V2의 보호 조건을 유지하고 가상환경 런처의 자식 프로세스를 native Windows Job 조회로 확인한다. V1·V2·probe·core·worker는 변경하지 않았다. 모델·GPU 실행은 root가 담당하며 기본 실행은 도움말만 표시한다.

```powershell
.venv/Scripts/python.exe tools/run-patchcore-local-feature-smoke-v3.py --execute
```

새 parent SHA256은 `1006f8afe78b9c8f6cd25a629572f5933281beac8c2d4feedd4667eebc0d272b`, native helper는 `7bcd7c991368d0e36b2b7621164f46fe9b9ffafb8c6f13ca9943d28336058fde`다. 준비 메타데이터 검사는 실제 고정 runtime의 17,158개 파일 목록을 확인했다. 파일 payload 전체 검증은 기존 probe가 Job 안에서 수행한다.

각 조회는 `QueryInformationJobObject`의 전체 PID 목록과 프로세스별 query-only handle을 사용한다. 같은 SID, 실제 Job membership, PID·생성 FILETIME, 살아 있는 상태를 두 번 확인하고 목록을 다시 읽는다. 권한·identity·membership을 확인하지 못하면 진행하지 않는다. 실행 중 GPU 감시에서는 이 시점에 검증한 Job 구성원만 기존 baseline 외 예외로 인정한다. 관찰한 모든 PID·시작 identity는 보고서에 보존하고 종료 후 GPU PID 목록에서 모든 관찰 PID의 부재를 확인한다. PID가 재사용된 경우도 보수적으로 미정리로 처리하며 타 프로세스를 종료하지 않는다.

V2의 실제 작업 `00000000-0000-4000-8000-9ad4a3385740`는 27.672초에 새 GPU PID 조건으로 중단됐다. 원본 SHA256 `3a808d497bb32e438ee934cfffdc0fcbfa48fab26c81f3565451fbf0c0f3f74b`와 비용을 보존한다. 당시 새 PID가 기록되지 않아 특정 자식 PID가 원인이었다고 확정하지 않는다. V2의 leader-only GPU 정리 증거도 전체 구성원 증거로 승격하지 않는다.

사용자가 허용한 stdlib-only native 시험은 실제 독립 가상환경 Python의 런처·중간 프로세스·실제 Python 3개를 같은 private Job 안에서 확인했다. suspended 시작, affinity4·BELOW_NORMAL, 전체 Job cleanup0과 각 시작 identity의 종료를 확인했다. Torch·torchvision은 import하지 않았고 GPU 문맥·nvidia-smi·SSH를 사용하지 않았다. 영수증은 `qa-output/patchcore-feature-smoke-v3/native-job-fixture-00087e7695174b91b20a968d6fe51b3f.json`, SHA256 `41a32b90a4b8a8d50e4b6fbb52fb4df39dfedd492beec87853a107c07e14ffce`다. 앞선 시험의 종료 확인 실패 영수증도 보존했다.

새 검사 41개가 통과했다. 이 중 하나는 명시적 opt-in native stdlib 시험이며 나머지는 모델 없는 순수·fake Job 검사다. 실행 명령:

```powershell
$env:MNC_NATIVE_JOB_MEMBER_TEST='1'
.venv/Scripts/python.exe -m pytest tests/test_local_gpu_job.py tests/test_patchcore_local_feature_smoke_v3.py -q --disable-warnings --junitxml=qa-output/patchcore-native-job-tests.xml
```

고정 GPU·FP32·fraction0.30·4GiB Job RAM·180초·free 6144/4096MiB·WDDM baseline 공유 조건은 V2와 같다. 신규 외부 GPU PID·자원 부족·telemetry 미확인은 우리 Job부터 중단한다. 성공하려면 특징 결과, runtime 검증, 실제 private Job cleanup0, 모든 관찰 PID의 GPU 부재가 함께 필요하다. 특징 호환성은 detection 성능·신뢰도·배포 자격을 의미하지 않는다.

근거: [Microsoft Job PID 목록](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_process_id_list), [CPython 3.12 런처 소스](https://github.com/python/cpython/blob/3.12/PC/launcher.c).
