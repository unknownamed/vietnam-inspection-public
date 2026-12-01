# D-FINE 첫 gradient 실패와 V3 수정

실제 진단 UUID `00000000-0000-4000-8000-1feb1dc9c141`는 워커83ad의 첫 optimizer step 전 `clip_grad_norm_(error_if_nonfinite=True)`에서 중단됐다. 진단 frame은 worker `train:477`, Torch `_get_total_norm:111`이며 peak allocated3,203,134,464B·reserved3,246,391,296B다. OOM 근거는 없다. 원래 guardian의 자기 정리 False는 보존하고, 부모의 별도 외부 quiescence 감사와 구분한다. 이 진단은 fit 성공이나 성능 달성으로 승격하지 않는다.

이 예외는 전체 gradient norm이 비유한 값이라는 사실만 보여준다. 개별 gradient의 NaN/Inf, 유한하지만 매우 큰 값의 norm overflow, 최초 loss scale overflow와 loss 내부의 불안정한 backward를 현재 기록만으로 구분할 수 없다. 유한 loss는 유한 gradient의 증명이 아니다. 초기 optimizer step 전이므로 learning rate를 낮추는 것은 해당 gradient 원인을 직접 해결하지 않는다.

고정 공식 D-FINE `956d1709…`의 `src/solver/det_engine.py:69–89`는 모델에만 autocast를 사용하고 criterion에서는 autocast를 끈다. 워커83ad는 criterion까지 같은 FP16 autocast 영역에 넣었다. V3는 이 구체적인 차이를 고친다. 모델의 floating 출력은 `.float()`로 differentiable하게 승격하고 정수·bool·DN metadata 및 targets는 보존한다. detach하거나 loss를 새 식으로 바꾸지 않는다. [고정 공식 학습 소스](https://github.com/Peterande/D-FINE/blob/956d1709314c2c6a4df6f34de232054578a7449f/src/solver/det_engine.py)

GradScaler의 초기 scale65536은 유지한다. PyTorch는 scale 조정 과정에서 step skip과 backoff를 지원하지만, 현재 실패를 곧바로 정상적인 overflow로 단정할 수 없다. V3는 자동 backoff·재노출을 추가하지 않고 실제 비유한 값이면 실패한다. [PyTorch2.9.1 GradScaler](https://github.com/pytorch/pytorch/blob/v2.9.1/torch/amp/grad_scaler.py), [AMP2.9 문서](https://docs.pytorch.org/docs/2.9/amp.html)

`mnc_harness/adapters/dfine_worker_v3.py`의 변경은 다음과 같다.

- 모델만 FP16 autocast, criterion은 autocast off 및 floating 출력 FP32다. `settings.amp="fp16"`, seed·COCO 초기값·TRAIN542·geometry410·optimizer·학습률·첫 step의 두 crop 평균은 그대로다. 새 worker runtime SHA는 새 binding을 만든다.
- raw loss와 가중치 적용 loss의 비유한 값을 모두 거부한다. 이전 empty-target box/FGL의 NaN 치환도 제거했다. 공식 empty matched reduction이 정상적으로 계산한0은 보존한다. 정상 이미지의300개 ordinary query VFL·DDF와 정확한0-query DN 생략은 유지한다.
- 정상 scaled backward, 불량 scaled backward, 전체 unscale 직후를 별도로 검사한다. NaN·양/음 Inf 개수, finite 절댓값 최대, FP64 L2 norm, 최대16개 비유한 parameter 이름과 count를 기록한다. 진단이 실제 gradient를 변경하지 않는다. 이상이 발견되면 첫 optimizer step 전에 중단한다.
- `fit-probe/numeric-diagnostics.json`에 phase, 정상·불량 loss 항과 합, scale, 실제 exposure·성공 step 수·자동 retry0을 원자적으로 보존한다. 비유한 합은 결측 값과 `finite=False`로 남기며0으로 그리지 않는다. 실패한 단계 이후의 불량 crop이나 checkpoint를 실행한 것으로 기록하지 않는다.
- 제한된 예외 category·식별자·상대 source frame·phase를 `failure-<UUID>.json`과 `failure-details.json`에 상시 보존한다. 원문 메시지·사진·tensor·locals·환경은 저장하지 않는다. 이미 로드된 Torch의 cached 통계가 실패해도 핵심 진단을 먼저 보존한다.

실제 parent client는 새 worker SHA·새 tiny bundle·새 assets runtime pins를 고정해야 한다. `numeric-diagnostics.json`은 최대256KiB, `failure-details.json`은 최대32KiB인 소유 metadata로만 사후 읽는다. fit 성공은 기존 정상/불량 loss·실제 optimizer update1·discard 목적 checkpoint roundtrip·runtime 검증·외부 정리에 더해 V3 수치 영수증의 phase `probe_completed`, 두 label, 세 유한 gradient 검사와 성공 step1을 확인해야 한다. 본학습은 해당 새 binding의 실제 fit 성공 후 원래 COCO 가중치에서 시작한다.

V3가 다시 실패하면 기록된 label/element count/FP64 norm으로 분류한다. 개별 비유한 값 없이 FP64 norm만 유한하면 FP32 norm reduction을 별도로 조사한다. scaled gradient부터 비유한 값이면 AMP scale overflow 가설을 검증할 수 있지만 확정은 아니다. 다음 대안은 별도 binding의 FP32 fit 또는 보호된 합성 criterion backward 격리다. AMP peak 약3GiB만으로 FP32의12GiB 예산 충족을 보장하지 않는다. precision 변경은 새 settings/geometry 등록이 필요하며 기존 FP16 선언을 유지한 채 몰래 끄지 않는다.

V3 전용20개와 기존 TRAIN/픽셀 계약 검사를 합친64개 로컬 검사가 통과했다. fake tensor로 precision 경계·gradient 통계·비유한 loss 거부·DN 보존·제한된 예외를 검사했다. Torch/model import·backward·추론·학습·SSH·GPU 실행은 하지 않았다. 실제 안정성과 개발 성능은 아직 확인되지 않았다.
