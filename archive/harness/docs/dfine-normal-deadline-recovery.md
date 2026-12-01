# 정상 시간 종료 후 독립 CPU 재검증

이 경로는 정상 `worker_timeout` 뒤 런타임 감사의 감시 간격이 초과되어 기존 산출물을 재검증해야 하는 경우를 다룬다. 자원 압력 중단으로 재분류하지 않는다. 기존 압력 복구와 원 학습 보고서·원장·실패 시간은 그대로 보존한다.

현재 보존 보고서는 `00000000-0000-4000-8000-e808b732001c`의 원시 SHA `17bd6fb60af7ca1054d99431022da1cd54c27bbf78885bc6f1400b77b9049c59`다. 모델은 392회·6,212개 노출까지 진행했으나 복구 대상으로 고정한 영구 산출물은 378회·5,988개 노출, 커서 `{epoch: 6, index: 0}`이다. 후자의 전체 payload SHA는 `6abe8cf21231068b405fcc2c72370aafb49d1209f0968e3dcf3e91ca5a300af9`다. 기존 런타임 감사 실패는 참으로 고치지 않는다.

새 계약은 원 보고서의 실제 정리 증명, 정상 시간 종료, 완전한 메타데이터 읽기, FP32 선언·중단 결과·마지막 유한 평균 손실, 선택한 published pointer→commit→receipt→payload 연결을 요구한다. 같은 고정 worker의 손실·기울기 유한성 검사 경로를 근거로 보존하며, CPU 검증이 텐서 내용을 새로 검사했다고 주장하지 않는다. 실패 또는 수치 오류 자료가 보이면 중단한다.

CPU helper는 기존 `3aa7` 보호 실행기 아래에서 전체 7.295GB 런타임과 원 소스들을 전후 검증하고, 선택 payload도 두 번 전체 SHA로 확인한다. 기존 private FD/UID1015/링크 금지, 4 CPU·8GiB·swap0·nice19, 호스트 메모리 32GiB 여유·PSI 0.5, 읽기 64MiB/s·cache advice, 900초·lease TTL15를 유지한다. 원 training-result, 진행 일지, 실패한 runtime 감사 파일도 전후 바이트 SHA로 직접 읽는다. named 10/20/40과 바로 이전 commit을 포함한 worker 읽기 범위도 보존한다. 모델 로드·역직렬화·CUDA 호출은 없다.

`tools/run-lab-dfine-deadline-generation.py`는 기본 실행하지 않는다. 등록된 원시 학습 보고서와 source registration을 받아 `poll_resources()`로 별도 현재 자원·정리 관측을 만들고 저장한다. remote monotonic은 같은 boot의 관측끼리만 비교한다. 후속 CPU 실행은 같은 로컬 시계 기준 30초 안의 관측과 원 종료 후 60초 이상 경과, 완전한 NVML·원 unit/identity 부재를 요구한다. CPU 시작 때도 새 PREFLIGHT와 보호 실행기 admission을 수행한다.

호출 API는 `run_protected(original_raw, clearance_raw, *, registration, job_id)`와 `validate_success(report, registration)`다. CLI는 고정 QA 경로의 `--stopped-job`, `--stopped-report-sha256`, `--clearance-sha256`, `--registration-sha256`, `--protected-job`, `--execute`만 받는다. SSH·ML 실행은 소유자가 별도로 수행한다.

원시 CPU 보고서는 `qa-output/dfine-deadline-generation/<CPU UUID>.json`, 원격 원시 영수증은 `/tmp/mnc-harness-1015/<CPU UUID>/deadline-generation-receipt.json`이다. `post_exit_audit`의 `deadline_generation_result`, `deadline_generation_receipt`, `deadline_generation_receipt_raw_base64`, `deadline_generation_receipt_sha256`를 함께 검증한다. `generation_helper_phase`와 `generation_helper_failure`도 읽기 오류와 구분하여 보존한다. 원 보고서 및 그 실패 행을 변경하지 않고 별도 정상 종료 복구 근거로만 소비해야 한다.

검사는 47건의 로컬 모델 없는 순수·명시적 fixture 검사다. 원 `17bd` 검증, 378/392 구분, 불명확한 원인·정리·수치/소스 오류 거부, CPU 전체 근거의 변조 거부와 실제 main의 시험용 SFTP/spec dispatch 전 경계를 포함한다. 실제 원격 CPU 재검증 성공이나 학습·성능 달성을 뜻하지 않는다.
