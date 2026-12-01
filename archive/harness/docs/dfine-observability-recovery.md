# 이용률 관찰 불가 안전 중단의 CPU 재검증

이 절차는 `other_gpu_utilization_unverified_under_load`로 우리 작업을 먼저 중단한 경우만 다룬다. 타인 부하가 실제로 증가했다고 해석하지 않는다. `cause_kind=utilization_observation_unavailable`, `positive_resource_cause_observed=False`를 유지한다. 기존 양성 압력 계약과 정상 마감 계약은 변경하지 않는다.

고정 입력은 원시 TRAIN 보고서·검토된 source registration·새 CPU 자원 관찰 영수증이다. 실제 정리와 동일 원장·실패 행·시간 비용을 확인한다. 기본 명령은 실행하지 않는다. 실제 실행은 root의 사전 검토 후 진행한다.

```powershell
.venv/Scripts/python.exe tools/run-lab-dfine-observability-generation.py --execute --yield-job <중단 UUID> --yield-report-sha256 <원시 보고서 SHA> --clearance-sha256 <새 CPU 관찰 SHA> --registration-sha256 <등록 SHA> --protected-job <미리 예약한 CPU UUID>
```

입력 경로는 고정 QA 폴더에서 결정한다. 임의 host·명령·모델·소스 경로를 받지 않는다. CLI는 기존 TRAIN `controller.lock`의 같은 잠금을 사용하며 파일을 생성하거나 내용을 쓰지 않는다. controller callback은 이미 이 잠금을 소유한 호출자만 `run_protected`를 사용한다.

`poll_resources(original_raw, registration=..., recovery_sha256=None)`는 root가 수행하는 제한된 읽기 전용 관찰이며 CPU 자원 영수증을 별도 저장한다. CPU는 GPU 이용률 해소와 독립적으로 판단하되, 호스트 여유·PSI·완전한 NVML 프로세스 목록·기존 unit과 프로세스의 실제 부재를 요구한다. 원래 중단 후 60초 이상, 부모 시계 기준 30초 이내의 새 영수증만 받아들인다. 서로 다른 호스트의 monotonic 값을 비교하지 않는다.

계산은 보호된 CPU unit 안에서만 수행한다. 4 CPU, RAM 최대 8GiB, swap 0, nice 19, 호스트 여유 32GiB, PSI 최대 0.5, 제한 시간 900초와 lease 15초를 유지한다. 읽기는 초당 64MiB와 캐시 해제 힌트를 사용한다. private runtime 전체를 두 번 검사하고, 선택된 공개 generation의 payload 전체 SHA와 pointer·commit·sidecar 및 작업자가 읽는 metadata closure를 전후 검증한다. 실패·수치 오류 파일도 직접 읽는다.

원래 보고서가 current pointer를 관찰했다면 그 정확한 pin을 요구한다. 이를 이전 initial checkpoint로 대체하지 않는다. current pointer가 관찰되지 않은 초기 중단에만 기존의 엄격한 initial fallback을 허용한다. 업데이트 수를 450으로 고정하지 않는다. 모델·optimizer 역직렬화나 새 tensor 유한성 검사는 수행하지 않는다.

완료 보고서는 `observability_generation_plan`, 실제 `observability_generation_receipt` 본문·원시 바이트 SHA, 전후 원장·runtime·payload·failure 검증을 결합한다. 기본 상태는 미검증이며 실제 CPU 완료·새 정리 증거가 모두 있어야 자격을 부여한다. 이전 보고서와 기존 workflow hold는 수정하지 않는다.

GPU 재시작 권한은 별도다. 동결된 reader의 전체 GPU idle 기반 process 이용률 0을 실제 per-process sample로 인정하지 않는다. 현재 `gpu_resource_report`는 항상 `known_resources_unavailable`과 `raw_per_process_utilization_evidence_not_registered`를 반환한다. 원시 NVML 표본의 새 검토·등록 없이는 CPU 검증 성공 후에도 GPU를 다시 시작하지 않는다.

41개 검사는 실제 중단 보고서의 읽기 전용 스키마, 명시적인 자원·완료 영수증 fixture, 가짜 연결, 기존 로컬 잠금으로 구성한다. 새로운 실제 SSH·ML·GPU·WSL 실행이나 실제 CPU 재검증 성공을 주장하지 않는다.
