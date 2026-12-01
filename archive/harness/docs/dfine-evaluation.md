# D-FINE의 부모 평가 연결

`ModelBinding`은 기존 `ReleaseModel`과 같은 canonical JSON component 지문을 사용한다. runtime은 runtime-registration JSON 전체, policy는 inference-policy JSON 전체, provenance는 evaluation-registration JSON 전체다. `JsonPart(file=각파일)`로 재검증할 수 있다. 원래 파일 바이트 SHA 핀과 canonical component 지문은 구분하여 보존한다.

`mnc_harness/dfine_evaluation.py`는 고정 D-FINE worker의 native 원본 좌표 출력을 기존 `comparison` 평가기와 `qualification` 목표 검사에 연결한다. 모델·Torch import, 실행, SSH, threshold 탐색, 보정 fitting을 수행하지 않는다. 기존 비교·worker·guard 파일은 변경하지 않았다.

신뢰된 부모는 `DfineEvaluationRegistration` JSON을 먼저 작성하고 그 파일 자체를 `FilePin`으로 고정한다. 등록에는 checkpoint·sidecar, assets, 공식 source ZIP·inventory·COCO 초기 가중치, worker·geometry 코드, settings·원본 TRAIN manifest, 고정 DEV manifest·기존 공통157 cohort, Linux runtime registration, resource policy, inference policy 파일의 절대 경로와 SHA가 필요하다. checkpoint는 역직렬화하지 않고 바이트 SHA와 sidecar의 source/tree/TRAIN 회원/설정/runtime-code binding을 대조한다. 실제 training-purpose의 중간 epoch checkpoint도 허용하며40 epoch 완료를 요구하지 않는다. fit-probe-purpose 가중치는 현재 worker의 predict 계약에 맞지 않는다. checkpoint의 실제 생성 이력은 이 JSON만으로 증명되지 않으므로 등록 자체는 신뢰된 학습 소유자가 제공해야 한다.

inference policy의 정확한 필드는 `schema_version=1`, `policy_version=dfine_native1024_stride512_global100_v1`, `tile_size=1024`, `stride=512`, `score_floor=0.005`, `global_nms_iou=0.5`, `global_top_k=100`, `common_top_k=5`, `source_class=0`, `comparison=score_greater_than_or_equal`, `scores_are_calibrated_probabilities=false`, 그리고 부모가 실행 전에 등록한 `image_threshold`, `region_threshold`다. threshold 기본값이나 자동 선택 함수는 없다. native 평가는 worker의 global top100을 사용한다. common top5는 같은 image gate를 유지하고 위치 박스만5개로 제한한다. 별도12개 표시 상한을 평가 정책에 추가하지 않는다.

`stage_dfine_development_inputs(dataset, 새독립폴더)`는 부모가 고정 DEV175 바이트를 확인하고 opaque ID의 `.image` 파일로 복사하는 명시적 유틸리티다. 반환 payload의 필드는 opaque ID·이미지/픽셀 SHA·크기·staged 경로뿐이다. GT, 불량 여부, source 이름, group, TRAIN metadata는 worker에 전달하지 않는다. 원본·설정 폴더와 겹치는 staging은 거절한다. 서버로 옮겨 경로가 바뀌면 부모가 실제 전송된 request 파일의 새 SHA를 고정해야 한다. 부모는 request의 모든 논리 회원·바이트/픽셀 SHA·크기를 DEV registry와 대조하고 worker가 native 원본 좌표로 돌려준 출력만 받는다.

각 `DfineBatchEvidence`는 로컬에 보존한 절대 UUID 소유 폴더와 그 안의 request·result·guardian receipt·독립 post-exit audit·runtime receipt 파일 핀을 포함한다. 파일은 symlink/reparse 경로를 허용하지 않는다. 실제 remote cwd가 로컬 mirror 경로와 같다고 가정하지 않으며 검증기의 remote cwd는 같은 UUID여야 한다. 실제 부모가 받은 불변 mirror를 등록해야 한다.

실제 수치 채택은 명시적으로 주입한 `DfineExecutionVerifier.verify_execution` 없이는 실패한다. 기본값은 미연결이다. `VerifiedDfineExecution`을 생성하거나 JSON에 cleanup=true를 쓰는 것은 실제 보호 증명이 아니다. 신뢰된 concrete verifier는 고정 guardian/source/spec, reviewed predict command·argument·request/output pin, GPU UUID·allocator/resource policy, 승인 Linux runtime registration 및 사전/사후 tree 검증, unchanged 입력, 소유 UID·PID/start/cwd/private PGID/cgroup과 worker exit0을 확인해야 한다. 이어서 guardian 밖에서 관측한 inactive unit, guardian 부재, 자식/cgroup/GPU 잔여0과 신선한 실제 NVML telemetry를 확인해야 한다. 그 검증 결과가 exact expectation SHA에 묶였는지 이 모듈이 다시 검사한다. 실패·timeout·연결 종료의 정리만 확인된 결과를 성공한 inference로 바꾸면 안 된다. 모델 worker의 자기 보고나 Event만으로 대신하지 않는다.

현재 concrete lab verifier는 아직 이 모듈에 연결하지 않았다. 단위 검사의 verifier는 명시적인 합성 fixture이며 실제 서버 보호 영수증이 아니다. root의 실제 실행 소유자가 독립 audit를 검증하는 구현을 제공한 뒤에만 사용할 수 있다.

호출 순서는 다음과 같다. `registration_pin`과 `batches`는 신뢰된 서버 코드가 보존한 파일 핀이며 HTTP/model payload에서 받지 않는다.

```python
report = evaluate_dfine_batches(
    trusted_dataset, registration_pin, tuple(batches),
    verifier=concrete_owned_guard_receipt_verifier,
)
```

모든 batch는 정확한 회원 집합·tile/query ID·score·원본 normalized xyxy를 검증한다. raw 후보를 삭제하거나 다시 정렬하지 않고 기존 `global_nms`를 재계산해 worker의 top100과 같아야 한다. 중복·unknown·잘못된 좌표·NaN·변경된 NMS·체크포인트 불일치·receipt pin 변경은 실패한다. 원시 score는 보정 확률이 아니며 confidence는 `None`으로 유지한다.

기존 maximum-cardinality one-to-one, class-agnostic IoU0.5와 원래 모든 GT를 그대로 사용한다. full175는 불량53·정상122·GT93, 기존 common157은 불량35·정상122·GT59다. 새 D-FINE의 TRAIN542와 DEV의 byte/pixel 교집합0을 부모가 확인하더라도 기존157 회원을 새로 선택하거나 전체175와 분모를 합치지 않는다. 원래 공통157이 완료됐어도 나머지18장이 빠지면 전체175 지표와 clean157 지표를 모두 보류한다. 완료된 전 회원 결과만 기존 recall≥95%·normal FPR≤2% 목표 검사에 전달한다. 위치 지표에 새 통과 기준을 만들지 않는다.

노출된 DEV, 잠정 후보 group, 확인되지 않은 실물 독립성·제품 범위를 보존한다. 목표를 달성해도 release/factory qualification은 false이고 CAL/FINAL 증거를 만들어내지 않는다. report는 원래 public surface proxy의 범위만 기록한다.

검사: `.venv/Scripts/python.exe -m pytest tests/test_dfine_evaluation.py -q`. 합성 request/result와 소유 receipt fixture로 실제 기존 scorer·목표 계약을 검사하며 ML·GPU·SSH를 실행하지 않는다.
