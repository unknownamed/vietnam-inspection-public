# 작은 CPU 감시자 진단

`lab_diagnostic_guard.py`는 동결된 `lab_guard.py` SHA `3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659`의 별도 버전이다. 기존 정의 중 `run_guardian`에만 진단 기록을 추가했다. 자원 한도, 승인, 소유 검증, lease, 신호 대상, 정리 판정은 원본과 같다. 예외는 허용된 오류 코드와 최대 8개 모듈명·함수명·줄 번호로 기록하며 원문 메시지, 경로, 지역 변수, 환경은 저장하지 않는다. 작은 단계 파일은 최대 초당 두 번 갱신한다.

원본 CPU 복구 작업 `00000000-0000-4000-8000-b7f35452c18b`의 보고서 SHA는 `2ade01221c00e50dafadd7bf15c84178c5a8d050ace8768b980b8346612999f9`다. 실제 guardian은 `guardian_evidence_or_worker_failed`이고, worker 신원은 있으나 `worker_exit_code`는 없다. 원본 소스상 이는 정상 감시 루프의 종료 코드 기록 이전 예외 경로와 일치한다. 단명 자식의 cgroup 목록·신원 읽기 사이 종료는 가능한 원인이지만 **실제 원인은 아직 확인하지 못했다**. 216초라는 시간이나 최종·임시 산출물 네 개의 부재로 helper 단계를 추정하지 않는다. 원본 실패·비용·학습 장부는 변경하지 않는다.

`tools/run-lab-cgroup-exit-race.py`의 기본 호출은 아무 작업도 하지 않는다. 검토된 부모 실행 명령은 다음 하나다.

```powershell
.venv/Scripts/python.exe tools/run-lab-cgroup-exit-race.py --execute
```

부모만 접속한다. 새 UUID의 독립 디렉터리, systemd unit, private PGID에서 고정 CPU worker를 실행한다. worker는 12초 이내·최대 120회, 회당 `/usr/bin/true` 네 개를 기다려 회수하며 자기 unit 정보만 조회한다. 감시 한도는 CPU 4개 affinity·nice19, RAM 8GiB·swap0·OOM1000, 호스트 RAM 여유 32GiB, CPU 작업 30초, lease TTL 5초다. 다른 프로세스의 신호·GPU 컨텍스트·모델 import·체크포인트·7.3GB runtime 스캔은 없다. 식별 claim은 소스와 원본 실패에 묶여 한 번만 생성되며 재시도를 위해 지우지 않는다.

worker가 갑자기 종료돼도 guardian 예외와 마지막 단계는 별도 기록된다. 부모는 먼저 작은 기본 정리 증거를 저장하고, 최대 16KiB씩 네 개 진단 파일을 읽은 뒤 새 proc/unit/NVML 정리를 검사한다. 부가 파일 읽기 실패는 앞서 얻은 기본 정리 증거를 지우지 않는다. 불완전한 NVML은 정리 성공으로 처리하지 않는다. 관찰·소스 사본은 새로운 QA UUID에 보존하고 SSH를 닫는다. `tiny_diagnostic_observed`는 정리된 진단 관찰을 뜻하며, 원래 실패 원인이 재현됐다는 뜻은 아니다.

모든 산출물은 `diagnostic_only=True`, `training_qualification_allowed=False`다. 성공해도 중단된 학습의 runtime·checkpoint 복구 증거가 되지 않는다. 실제 결과에 따라 원인을 좁힌 뒤 별도 검토된 보호 CPU 복구 경로가 필요하다. 이 구현 작성자는 SSH·ML·GPU를 실행하지 않았다.
