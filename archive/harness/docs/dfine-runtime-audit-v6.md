# 런타임 감시 V6와 메타데이터 진단

동결된 TRAIN V5 `ca1b7c...`와 실제 d5fa 원보고서는 보존한다. 원보고서 SHA는 `17bd6fb60af7ca1054d99431022da1cd54c27bbf78885bc6f1400b77b9049c59`다. GPU 작업은 정상 시간 경계에서 끝났고 외부 정리는 확인됐지만 런타임 검증은 실패했다. 감시 횟수 1과 최대 간격 0.6937389048초는 두 번째 감시 호출의 `lab_training_audit_monitor_stale` 경로와 일치한다. 감시기의 상태 조회와 첫 파일 순회 전 메타데이터 처리 중 어느 부분이 그 시간을 썼는지는 이 기록만으로 구분할 수 없다.

`lab_training_guard_v6.py`는 검증의 원래 소유·모드·인벤토리·SHA 조건을 유지한다. manifest 항목과 canonical JSON fingerprint, 최종 디렉터리와 패키지 메타데이터 반복에 감시 호출을 추가한다. canonical JSON SHA는 원래 함수와 같아야 한다. 0.5초 제한과 180초 CPU 예산을 유지하며 느린 읽기 뒤 시계를 초기화하지 않는다. 개별 control/resource 읽기와 전체 감시 호출 시간도 검사한다. 오류에는 허용된 코드·단계·함수·행만 기록하고 원문 메시지·환경·지역변수는 저장하지 않는다.

`run-lab-runtime-metadata-probe.py`는 별도의 비자격 진단이다. 기본 실행은 도움말만 출력한다. 명시 실행은 기존 같은 TRAIN 장부 잠금을 보유하고 CPU guardian `3aa7...` 아래 45초, RAM 8GiB, swap 0, affinity 4, nice 19, OOM 1000, lease 5초와 host reserve 32GiB를 사용한다. worker는 고정 manifest/owner 두 메타데이터 파일만 읽는다. 원래 prefix는 site 순회 직전에 자르고 새 prefix와 검사 결과를 비교한다. 설치 라이브러리·체크포인트 payload를 읽거나 패키지·Torch·모델을 import하지 않는다. NVML은 상태 조회에만 사용한다.

진단 성공은 실제 같은 UID/cwd/프로세스 키, kernel caps, 새로운 외부 proc/cgroup/NVML 정리, SSH 종료, 원시 자료 SHA와 0.5초 관찰 경계를 모두 요구한다. 첫 기본 정리 기록은 자료 수집 실패 시에도 보존하되, 자료 수집 후 새 외부 감사가 없으면 성공하지 않는다. 결과는 `training_qualified=False`, `runtime_payload_verified=False`이며 원래 d5fa의 실패를 성공으로 바꾸지 않는다. 장부·claim·원보고서를 변경하거나 TRAIN을 예약하지 않는다.

Root만 검토된 다음 명령을 실행할 수 있다. 이 문서 작성과 검사는 실행을 하지 않았다.

```powershell
.venv/Scripts/python.exe tools/run-lab-runtime-metadata-probe.py --execute
```

순수 검사: `test_lab_runtime_metadata_probe.py`, `test_lab_training_guard_v6.py`, `test_dfine_postexit_runtime_diagnostic.py` 총 43개 통과. 명시적 가상 SFTP 전송만 사용하며 ML·SSH·프로세스를 호출하지 않는다. 새로운 TRAIN 후속 profile 등록과 보호된 CPU의 정확한 378 checkpoint 재검증은 별도 요건이다.
