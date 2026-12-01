# 학습 메타데이터 reader 복구 근거

`dfine_audit_recovery.py`는 고정 TRAIN V5의 메타데이터 reader 오류를 별도 근거로 재검증하는 순수 계약이다. SSH, 작업 실행, 모델 로딩, 원장 변경, 재개 권한을 제공하지 않는다. 현재 `run-lab-dfine-train-audited.py`의 `normal_reader_failure_recovery_connected`는 `false`이며, 이 계약을 소비하는 실행기·guardian은 등록되지 않았다.

대상은 원래 guardian이 정상 청크 제한 시간 또는 완료를 기록했고, 보호 runtime 사후 검증과 실제 정리까지 성공했으나 기존 reader의 확인된 `AttributeError` 272행 때문에 확장 감사를 보존하지 못한 경우다. 자원 압력, 엔진·수치 실패, lease 오류, 정리 미확인은 이 경로의 대상이 아니다. 실제 90bd 압력 중단과 4cc CPU 자원 복구는 기존 별도 경로를 유지한다.

호출자는 해시로 고정한 기존 core/guardian namespace, 검토한 reader profile, 원래 `JobSpec`과 binding/runtime evidence를 전달한다. `validate_reader_recovery(original_report, *, original_raw_sha256, fresh_audit, fresh_audit_raw_sha256, spec, evidence, guard, core, reader_profile)`는 정확한 원본 raw bytes를 새 감사 envelope에 보존하고 다음 조건을 확인한다.

- 원 guardian의 정책·작업·학습 run·chunk·approval·runtime과 원래 보고서가 일치한다.
- 새 감사는 같은 guardian 영수증을 다시 읽고, 같은 boot에서 더 늦은 독립 관측으로 unit·프로세스·GPU 정리를 확인한다. 완전한 NVML 관측과 실패·수치 파일의 명시적 읽기 결과가 필요하다.
- 새 reader와 wrapper/core 소스 핀이 검토된 profile과 일치한다. 새 감사는 모델·GPU·학습·guardian을 시작하지 않는다.
- 원본 사본에 새 metadata만 적용한 별도 classification view를 기존 고정 `classify_chunk`로 검증한다. immutable generation의 payload SHA, pointer/commit/sidecar, binding, cursor와 수치 실패 차단은 이 기존 검증을 그대로 사용한다.

반환값은 원본 보고서 핀, 새 감사 핀, classification view SHA, 확인된 durable generation과 별도 auditor 비용을 담는다. 원본 실패 보고서와 실패 원장 행은 재분류하거나 덮어쓰지 않는다. 원래 학습 시간과 비용은 그대로 두며, 미확인 LLM 사용량을 0으로 바꾸지 않는다. `resume_authorized=false`, `metrics=null`이다.

새 감사 envelope는 `schema_version`, `purpose`, `audit_id`, `target_job_id`, 원본 `original_report`, `reader_profile`, `post_exit_audit`, `source_pins`, 시작·종료·소요 시간 및 실행·정리 범위의 명시적 boolean을 갖는다. 원본과 envelope의 raw record는 각각 `path`, `sha256`, `bytes`, `raw_base64`, `value`를 가지며, 중복 JSON 키·비유한 수·불일치 raw bytes를 거부한다. 실제 auditor가 이를 만들고 별도의 검토된 소비자가 원장·원격 claim lineage를 연결하기 전까지 과거 정상 reader 실패 행은 보류 상태다.

검사는 명시적인 모의 OS/정리 관측과 작은 generation metadata를 사용한다. 고정 core의 실제 분류 함수를 호출하지만 연구실 실행·학습·모델 역직렬화 검증은 아니다. `tests/test_dfine_audit_recovery.py`의 56건은 정상 pause/완료, 원본·시간 보존, 일관되게 재해시한 위조 lineage, 불완전 정리, reader 외 오류, 수치 실패, 누락된 실패 읽기 결과, fresh audit·source·비용 불일치를 확인한다. 원본의 작은 실패 감사에 이미 기록된 수치·엔진 실패도 새 감사의 정상 관측으로 지울 수 없다.
