# 학습 전용 보호기: 검토된 별도 버전

`mnc_harness/lab_training_guard.py`는 기존 `lab_guard.py` SHA-256 **`3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659`**를 복사한 독립 버전이다. 원본 보호기와 기존 CUDA·fit·asset 실행 파일은 변경하지 않았다. import는 실행·SSH·모델 로드·디렉터리 생성을 하지 않는다. 이 문서와 단위 검사는 새 실제 학습 실행 증거가 아니다.

기존 CPU, smoke, shared inference120, fit probe300, runtime probe300 모드의 한도는 유지한다. 새 `shared_training`만 아래의 정확한 worker와 사전 승인 계약을 사용한다. 기존 inference120을 큰 모델 추론에 재사용하지 않는다. 실제 CUDA 기초 검증의 전후 runtime 해시를 포함한 시간이 약133초였으므로, 별도 D-FINE DEV inference600 모드는 후속 버전에서 검토한다.

## 현재 고정 프로필

- worker: `dfine_worker_v2.py`, SHA **`83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7`**.
- remote worker: `/tmp/mnc-harness-1015/assets/dfine-pixel-contract-v3/code/mnc_harness/adapters/dfine_worker.py`.
- assets: 같은 correction root의 `assets.v3.json`. upstream source·COCO weights는 기존 `dfine-train-seed42-v2` 경로를 유지한다.
- TRAIN manifest: 기존 `dfine-train-seed42-v2/train/train-manifest.json`; settings도 기존 v2의 `settings.json`.
- 원본 TRAIN542, 양성43/정상499, native box56, class0 의미, 원본 회원/라벨/픽셀/역할 지문을 그대로 확인한다. GPU worker가 사진을 읽을 때 해당 SHA를 다시 확인한다.

v2 worker는 원래의 canonical RGB header를 포함한 decoded-pixel 해시 계약을 복원했다. 실패한 이전 be1 fit을 성공으로 바꾸거나 기존 산출물을 덮어쓰지 않는다. **새 프로필의 실제 fit 성공과 정리 증빙이 없으면 이 보호기는 학습을 받지 않는다.**

## 자원과 시간

`shared_training_policy(shared_authorized_ref=...)`의 기본 total chunk는 1800초이고 상한은 3600초다. 기존 `GuardPolicy`의 다른 모드 기본값30초를 보존하기 위해 새 모드의 기본 구성은 이 명시적 helper를 사용한다.

| 항목 | 요구 |
| --- | --- |
| CPU·호스트 RAM | 최대4코어, 최대8GiB, swap0, OOMScoreAdjust1000, nice19 |
| CPU 실제 강제 | CPU cgroup 또는 검토된 worker의 kernel affinity 증명; 전체 unit 구성원과 union≤4를 다시 확인 |
| GPU | allocator≤12000MiB, fraction≤.25, context 여유≥1024MiB, 물리적 free reserve≥16GiB |
| 감시·lease | poll≤.25초, lease TTL≤15초, fresh typed NVML/cgroup 증거 |
| 자원 압박 | 새 타인 compute PID, 타인 메모리 증가·사용 압박, headroom/PSI/커널 제한 이상이면 우리 작업부터 중단 |
| 종료 | 검증한 우리 PID/UID/start/cwd/PGID만 TERM, 최대.5초 뒤 KILL; 전체 owned unit 종료와 외부 zero-resource 확인 |

안정적으로 상주한 다른 UID 작업만으로 일괄 금지하지 않는다. PyTorch allocator 비율은 native CUDA/context 메모리나 타인의 갑작스러운 할당을 하드 격리하지 못한다. 보호기는 표본 감시와 보수적 여유를 제공하며 다른 작업의 OOM을 절대 보장한다고 표현하지 않는다.

전체 chunk 안에 **180초의 CPU post-exit 검증 시간**을 예약한다. worker 종료 기준은 `total−180`이며 guardian 시작부터의 준비·모델 전 runtime 해시도 포함한다. 위험·lease EOF·시간 종료 때 GPU 작업이나 새로운 체크포인트 저장을 더 기다리지 않는다. 기존 검증된 체크포인트만 재개한다.

worker가 완전히 종료되고 점유가 제거된 뒤 guardian이 CPU/RAM cgroup 안에서 runtime 전체 바이트와 command 핀을 다시 검사한다. 동기 `TrainingAuditMonitor`가 이 해시의 파일/1MiB 경계에서 lease·EOF, kernel readback과 실제 자원 압박을 계속 확인한다. poll 목표는 최대.25초이며 실제 관측 간격도 기록한다. 스케줄링·I/O 지연을 포함한 간격이 별도 상한.5초를 넘거나 총 시간·안전 조건이 깨지면 검증 실패로 남긴다. 새로운 GPU 작업은 없다. 이 callback이 없는 기존 모드의 runtime 검사 동작은 그대로다.

성공한 post-exit 파일은 `OWN_UUID/guardian-runtime-postexit.json`이다. state는 `training_runtime_postexit_verified`, registration·job ID·guardian source SHA·실제 감시 간격·`gpu_work_continued=false`를 담는다. guardian 영수증의 `training_runtime_postexit_verified=true`와 `{path,sha256}` 핀이 이를 참조한다. worker가 code75 또는 KILL로 끝났다면 worker의 기존 runtime 영수증을 성공으로 바꾸지 않는다. 별도의 guardian CPU 증거로 구분한다. 외부 caller는 unit inactive·cgroup empty·guardian absent·owned process scan·새 실제 typed NVML zero를 별도로 확인해야 한다.

정상 학습 완료 시에도 worker는 CUDA context를 가진 채 runtime 전체를 다시 읽지 않는다. 가벼운 package origin/backend 확인 뒤 `training_worker_complete_pending_guardian_postexit`로 종료하며, 최종 전체 해시는 GPU 작업이 끝난 뒤 guardian만 수행한다. 기존 다른 모드는 원래 전후 검사 경로를 유지한다.

## 사전 승인 파일

`ReviewedCommand`에는 다음이 필요하다.

```text
training_scope = dfine_x_original_train_shared_chunk_v1
training_approval_pin = (OWN_UUID/training-approval.json, exact_sha256)
```

승인 파일과 그 모든 input/report/receipt/checkpoint 핀은 `readonly_file_pins`에 포함한다. 승인 파일은 신뢰된 부모가 실제 fit 결과와 정리를 검토한 뒤 생성하며 HTTP·모델 출력에서 받지 않는다. schema1의 정확한 키는 다음과 같다.

```text
schema_version, purpose, approved_by, training_run_id, chunk_index, job_id,
gpu_uuid, binding, runtime_registration, policy_sha256,
assets, train_manifest, settings, fit_parent_report, fit_receipt,
training_mode, resume_checkpoint, prior_chunk_report
```

`purpose`는 scope와 같고, `approved_by`는 `trusted_parent_after_actual_fit_and_cleanup_v1`이다. 두 문자열만으로 승인하지 않는다. 고정 프로필의 실제 fit raw 영수증 경로·바이트 SHA, 동일8개 binding, 원래 TRAIN 지문 재계산, 고정 command/worker/Python/runtime/policy, 정상+양성의 유한 loss와 실제 optimizer/checkpoint roundtrip, 측정 peak, typed 실제 정리 기록을 함께 확인한다. fit이 실패했거나 메타데이터만 존재하면 시작하지 않는다. 이들 기록은 과거 실제 검증에 대한 부모의 신뢰된 핀이고, 실행 직전에는 새로운 실제 resource admission도 수행한다.

`checkpoint_roundtrip=true`만으로 통과하지 않는다. 원래 fit UUID의 `probe-roundtrip.pth`, 실제 `probe-roundtrip.receipt.json`, raw fit receipt의 체크포인트 SHA가 모두 같아야 하며, sidecar는 purpose=`fit_probe_discarded`, updates1/exposures2/cursor0/미완성 gradient 없음이어야 한다. raw checkpoint와 실제 sidecar 바이트 핀도 command의 읽기 전용 목록에 포함한다. 이는 증거 해시 용도이며 모델 초기값으로 사용하지 않는다. 부모의 bounded raw readback·host pressure/idle I/O 기록, 실제 allocator budget/fraction, 실제 worker PID/UID/cwd/PGID/GPU 환경, settings/contract 지문 및 검토된 fit-v2 client 소스 SHA도 확인한다.

허용 command는 다음의 고정 순서뿐이다.

```text
train --assets FIXED_ASSETS_V3 --train-manifest FIXED_ORIGINAL_TRAIN
      --settings FIXED_SETTINGS --device cuda --output OWN_UUID/training
      --fit-receipt ORIGINAL_FIT_UUID/fit-probe/fit-probe-receipt.json
      --fit-receipt-sha256 EXACT_SHA
      [--resume PREVIOUS_UUID/training/latest.pth --resume-sha256 EXACT_SHA]
```

첫 chunk는 `fresh_coco`, index0이며 resume/prior report가 없다. probe weights는 학습 초기값이 될 수 없다. 후속 chunk는 새 UUID/output을 사용하고 이전 checkpoint와 sidecar를 읽기 전용으로 참조한다. raw checkpoint는 private regular file, 단일 링크, mode0600, 최대2GiB이며 모델을 역직렬화하지 않고 해시로 확인한다.

## 재개·중복·지속 기록

동일 binding/runtime에 대한 persistent claim은 `APPROVED_ROOT/.training-claims/<fingerprint>/`에 있다. 식별자는 GPU·run UUID 변경으로 우회할 수 없고, reservation의 `O_EXCL`과 immutable chunk 기록으로 중복 시작을 막는다. claim에는 guardian의 실제 UID/PID/start/cwd/PGID/cgroup과 승인 SHA를 보존한다. crash reservation과 불명확한 이전 상태는 자동 삭제하지 않는다. 성공/실패·비용 기록을 지우고 재시작하는 기능은 없다.

일반 자동 재개는 실제 부모 기록의 `training_chunk_paused_and_cleanup_verified`만 허용한다. 같은 training run, 다음 chunk index, 이전 guardian source·runtime post-exit 파일의 **실제 보존된 바이트 핀**, 실제 정리, 그리고 진전한 durable checkpoint가 필요하다. 부모 보고서는 현재 UUID의 읽기 전용 `prior-chunk-report.json` 등으로 보존한다. `initial_resume`에는 처음 읽은 checkpoint의 cursor/updates/exposures를 보존하며, 후속 durable updates가 이보다 커야 한다.

여기서 예약된 chunk 종료는 guardian의 `worker_timeout`과 .5초 TERM/KILL일 수 있다. code75나 새 `training-result.json`을 요구하지 않는다. 그보다 앞서 이미 완성된 checkpoint 쌍을 부모가 실제로 다시 읽고, 진전·source/runtime·전체 정리를 확인한 경우에만 paused로 구분한다. 이를40epoch 학습 완료로 바꾸지 않는다.

checkpoint는 purpose=`training`, `gradients_pending=false`, 동일 binding/settings, 정확한 optimizer 경계여야 한다. epoch별63 updates,998 exposures, accumulation16을 이용해 cursor와 횟수를 교차 확인한다. 마지막40epoch/2520updates/39920exposures에 도달한 모델을 다시 학습하지 않는다. 종료 직전의 partial accumulation이나 아직 저장되지 않은 cursor를 이어가지 않는다.

worker의 checkpoint와 sidecar는 각각 atomic replace이지만 두 파일을 동시에 commit하지는 않는다. 그 사이 KILL되어 두 핀이 불일치하면 보류한다. 이 첫 버전은 `latest.pth`만 받으며 다른 named snapshot을 임의 선택하지 않는다. 자원 압박·lease 실패·engine/NaN·정리 불명확·진전 없음도 자동 재개하지 않는다. 특히 압박이 계속되면 CPU runtime 감사도 멈추므로, NVML 여유가 돌아왔다는 메타데이터만으로 부족한 runtime 증거를 대신하지 않는다. 후속 복구는 충분히 안정된 자원 상태에서 별도 보호된 CPU 재감사와 명시적 버전 계약이 필요하다.

## 검사 범위

`tests/test_lab_training_guard.py`는 합성 회원 지문·명시적 파일/자원 reader fixture만 사용한다. 실제 모델·fit·프로세스·GPU·SSH는 실행하지 않는다. 기존 source SHA 및 보호 helper AST의 동일성, 기존 모드의 허용/거부 한도 동등성, 새 한도, 실제 fit·동일 binding gate, TRAIN/DEV 차단, 엄격한 argv, durable resume, duplicate/crash claim, lease EOF·압박·감시 지연과 Python3.10 구문을 검사한다. 이 새 모드 자체의 Linux/systemd/ML live 실행 증거는 아직 없다.
