# 고정 DEV D-FINE 추론 보호기

`mnc_harness/lab_dfine_inference_guard.py`는 별도 버전이다. 원본
`lab_guard.py` SHA-256
`3a7e2ba6cc694620ab6cd3c712ff5301a22ca15197e46cad21d7597c36a20659`의
기존 다섯 모드를 보존한다. 감시 중 파일 해시와 GPU 종료 후 CPU 검증은
`lab_training_guard.py`
`b78575d24bee450a16f755a4a096c6bc5fc13d6bd0be93b1795f20fca1d27d57`에서
검토된 구조를 가져왔다. 두 원본 파일과 worker83, 기존 fit client는 수정하지 않는다.

이 버전은 소스 준비물이다. 실제 학습이 성공했다는 증거가 없으며 실행 준비 완료를
뜻하지 않는다. `INFERENCE_TRAIN_CLIENT_SHA256=None`으로 등록되지 않은 부모는
승인할 수 없다. 새로운 수치 계산 worker나 학습 client를 사용할 때는 별도 검토 후
고정 프로필을 갱신하고 새 소스 해시를 남긴다. HTTP나 임의 CLI 인자로 출처를 등록하지 않는다.
모듈 import는 inert이며 SSH·모델·GPU를 시작하지 않는다.

## 범위와 자원

새 모드 이름은 `shared_dfine_dev_inference`, scope는 정확히
`dfine_x_native1024_dev_inputs_only_predict`이다.
`shared_dfine_dev_inference_policy(shared_authorized_ref=...)`는 총 600초를
기본값·상한으로 사용한다. 이 안에서 180초를 CPU 사후 검증에 남기므로 초기 pin
검증부터 모델 실행 종료까지의 예산은 420초이다. 25장 수행 시간이 실제로 이 범위에
맞는다는 보장은 없다. 부모는 미리 선언한 배치를 1~25장 구간으로 나눌 수 있으며,
실패·시간 초과·누락을 정상 사진으로 바꿀 수 없다.

새 모드의 상한은 CPU 4개, cgroup 메모리 8GiB, swap 0, nice 19,
OOMScoreAdjust 1000, allocator 12,000MiB와 fraction .25,
별도 context 여유 최소 1,024MiB, 물리 GPU 여유 최소 16GiB이다.
실제 CPU controller가 없으면 동일 cgroup 전원의 커널 affinity와 nice를 읽어
4 CPU 이내임을 검증한다. poll 목표는 최대 .25초이고 관측 감시 간격이 .5초를 넘으면
증빙을 거절한다. lease TTL은 최대 15초이다.

기존 `shared_inference`의 120초나 다른 기존 모드 한도는 늘리지 않는다.
상주한 다른 UID 작업 자체는 일괄 금지하지 않는다. 새로운 타인 GPU 프로세스,
타인 메모리·계산 증가, GPU 여유 감소, 호스트 압박, 약화된 커널 제한 또는 lease
상실에는 우리 작업부터 중단한다. 종료 신호는 UID·시작 시각·cwd·PGID·cgroup이
동일한 우리 private group에만 보낸다. 압박 때는 .5초의 기존 TERM/KILL 경로를
사용하며 체크포인트 저장을 기다리지 않는다.

샘플링은 타인의 갑작스러운 할당을 미리 차단하는 하드 GPU 예약이 아니다.
Torch fraction도 native CUDA/context 메모리 전체의 하드 한도가 아니다. 이 한계는
기존 guardian의 `limitations`에 남는다. 종료 후에는 외부 부모가 실제 unit 비활성,
프로세스·감시자 부재와 새 typed NVML 관측의 우리 점유 0을 확인해야 한다.

## 고정 소스·입력·정책

고정 worker는 correction v3 경로의 worker83
`83ad4bfff67231ac0e851d4d389aa733622bec7efa8eb68a06ece0ce3654d3a7`이다.
고정 assets는 `/tmp/mnc-harness-1015/assets/dfine-pixel-contract-v3/assets.v3.json`
SHA `24f96acb1876f9df7944e2c84b28e1c6aab80d349124bfc0ddaf098f41f93039`이다.
그 안의 원본 COCO 초기값·공식 소스 tree·pure training 모듈 pin과 실제 학습의
8개 binding 필드가 같아야 한다. CUDA CP310 환경 registration, root 소유의 고정
`/usr/bin/python3.10`, 모델 checkpoint pin도 동일하게 묶는다.

DEV root는 `/tmp/mnc-harness-1015/assets/dfine-dev175-v1`이다.
transfer plan SHA는
`9b789edeed8ba0aec72c1c3231edff67a1396f971cf9a20e48d6bee93620c3af`이며,
184개 파일·520,881,672바이트·175개 사진·7개 25장 배치이다.
전체 registry와 각 batch의 원본 byte SHA를 코드에서 고정한다.
요청은 지정 batch의 `sample_offset`부터 `sample_count`개의 연속 구간과 정확히
같아야 한다. 중복 ID, 순서 변경, 다른 사진, 원래 파일명, 라벨 또는 임의 필드를 거절한다.

후보에게 전달하는 `request.json`은 다음 필드만 갖는다.

```json
{"schema_version":1,"role":"DEV_INPUTS_ONLY","samples":[
  {"sample_id":"<opaque SHA256>","image_path":"<fixed opaque .image path>",
   "image_sha256":"<SHA256>","decoded_pixel_sha256":"<SHA256>",
   "width":2448,"height":2048}
]}
```

DEV GT·불량 여부·원래 split·제품군별 라벨을 후보에게 보내지 않는다. 모델이 받지 않는
부모 scorer에서만 기존 clean157/전체175 노출·진단 그룹을 유지한다. 이 데이터는
노출된 개발 자료이며 CAL이나 새 미사용 FINAL로 승격하지 않는다.

정책 byte SHA는
`0c7146f6d1a57df498e6d0037deb179f884efcceccb29cac847879f997251f66`이다.
native 1024 tile·stride512·score floor .005·global NMS .5·native top100,
common top5, 기존 image .3/region .1 계약을 그대로 고정한다. guard나 worker에서
임계값을 탐색하지 않는다. 출력 score는 보정된 확률이 아니다.

## 부모 승인 JSON과 실행 계약

부모는 fresh UUID 디렉터리 안의 `inference-approval.json`을 생성하고 모든 아래
파일을 `ReviewedCommand.readonly_file_pins`에 실제 byte SHA로 등록한다.
`JobSpec.verify()`는 순수 테스트의 `read_json` 주입을 사용하지 않는다. 소유 UID,
private 경로, symlink·hardlink·변경된 FD, duplicate JSON key를 검사하며 메타데이터는
2MiB 이내로 제한한다. 모델 checkpoint는 역직렬화하지 않고 읽기 pin과 실제 크기를
확인한다.

승인 필드는 정확히 다음과 같다.

```text
schema_version=1, purpose=INFERENCE_SCOPE, approved_by=INFERENCE_APPROVER,
evaluation_run_id, job_id, gpu_uuid, binding, runtime_registration, policy_sha256,
assets, checkpoint, training_parent_report, dev_parent_report,
dev_verification_receipt, dev_transfer_plan, dev_registry, dev_batch,
request, inference_policy, batch_index, sample_offset, sample_count
```

파일 참조는 `{path,sha256}`, checkpoint는 `{path,sha256,receipt:{path,sha256}}`이다.
실제 명령 인자 순서는 고정된다.

```text
predict --assets <fixed v3 assets> --request <OWN_UUID>/request.json
--checkpoint <TRAINED_UUID>/training/latest.pth --checkpoint-sha256 <SHA>
--device cuda --output <OWN_UUID>/predictions.json
```

`train`, `fit-probe`, `resume`, 외부 output, 추가 인자를 허용하지 않는다.
학습 checkpoint는 같은 GPU·runtime·모델 binding의 실제 완료 또는 정상 chunk 시간
종료 후 정리가 입증된 부모 보고서와 연결된다. `purpose=training`, pending gradient
없음, 양수 optimizer update, 정확 cursor/노출 수, checkpoint raw byte readback,
별도 sidecar 원본 SHA, CPU postexit artifact, b785 guardian 및 실제 typed cleanup이
모두 있어야 한다. probe checkpoint와 engine/NaN/미확인 정리 중단은 허용하지 않는다.
첫 버전은 실제 부모가 독립적으로 읽은 `latest.pth`만 허용한다. epoch20/40 이름만
붙인 파일은 별도 원본 byte·sidecar readback 계약이 추가되기 전에는 허용하지 않는다.

DEV CPU 검증은 verifier05fd·uploaderd0fc·ownerf713·helper26fe와 실제 전체 파일 해시를
고정한다. 부모 post audit의 `dev_input_verification_result`,
`dev_input_verification_receipt`, `dev_input_verification_receipt_sha256`를 원본 root
published receipt와 연결한다. 재검증 시 immutable root receipt의 과거 publication을
보존할 수 있으나 현재 job 결과에서 모든 stable 필드는 같아야 하고 현재 실제 종료
증빙이 있어야 한다. root receipt의 `guard_job_id`·`memory_trace`·`io_priority`만
publication 시점 차이를 허용한다. 과거 receipt를 새 작업 종료 증거로 대체하지 않는다.

이 문서의 artifact는 서명이 아니다. 신뢰된 고정 부모가 실제 서버 파일·외부 NVML·
unit/proc 결과를 독립 수집해 private 디렉터리에 보관해야 한다. 임의 JSON이나
`cleanup_verified=true` 한 필드만으로 실제 실행 증거가 성립하지 않는다.

## 종료·사후 검증·수집

작업자 성공은 먼저 `runtime-receipt.json`에
`dfine_inference_worker_complete_pending_guardian_postexit`를 기록한다. CUDA context가
있는 작업자 안에서 전체 runtime 사후 scan을 반복하지 않는다. guardian은 작업자를
회수하고 cgroup의 작업자 및 own GPU 점유가 없음을 확인한 뒤 CPU 검증을 수행한다.
그 동안 같은 lease·커널 readback·호스트/NVML 압박 감시를 계속한다.

성공하면 `guardian-runtime-postexit.json`은 state
`dfine_inference_runtime_postexit_verified`, 동일 runtime registration·job·source SHA,
`gpu_work_continued=false`, 실제 monitor 관측을 기록한다. `guard-receipt.json`에는
`dfine_inference_runtime_postexit_verified=true`와 그 artifact의 정확 path/SHA가 들어간다.
중단·scan 실패·lease 상실 시 false 또는 미확인이다. CLI는 worker 성공·worker 정리·
postexit 성공이 모두 있을 때만 0을 반환한다. guardian은 자기 자신의 종료를 증명하지
못하므로 실제 외부 정리 검증은 여전히 필수이다.

후속 고정 부모 inference client가 전체 175개 ID의 완료 장부, 입력·checkpoint·policy·
guardian receipt pin, 원본 좌표 출력 schema와 NMS의 재검증, 재시도 노출 이력 및 기존
DEV scorer 연결을 담당한다. 현재 guard만으로 모델 성능·배포·공장 검증을 승인하지 않는다.

## 검증 범위

`tests/test_lab_dfine_inference_guard.py`는 ML·SSH·실제 프로세스 실행 없이 고정 source,
기존 모드 보호 동등성, checkpoint triplet·DEV exact schema·GT 거절·source 누락,
1~25장 구간, lease·압박 중단, worker 사후 hash 분리를 검증한다. 실제 guardian 함수도
명시적 OS/process fixture로 실행해 작업자 회수 후 CPU hash 순서와 그 단계의 EOF·압박
실패를 확인한다. 실제 GPU 메모리 적합성·추론 시간·모델 성능은 검증하지 않았다.
